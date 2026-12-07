"""Offline wheel install check (S16-4, ADR-0038): the wheel installs with no network and runs.

    uv run --locked python -m tools.release.wheel_check --work DIR [--cache-dir UV_CACHE]

Builds the wheel and sdist of `bindline` into `DIR`, makes a fresh virtual environment there,
installs the runtime dependencies pinned by `uv.lock` (`uv export --no-dev`, with their hashes)
with `uv pip install --offline --require-hashes`, which resolves them from uv's local cache alone,
so nothing is fetched, and then the wheel itself with `--offline --no-deps`. It then runs the
INSTALLED `bindline check` on the README's quickstart files and requires every output file's
SHA-256 to equal T4's runner receipt at `b0e8ba3`, under the same guards as
`tests/tools/test_t4_outputs_pinned.py` (TT-10): the README command is the one the receipt ran,
every run in the receipt hashed the same files, and those include `run.REQUIRED`.

Offline is the default and the claim. The dependencies must already be in uv's cache: `uv sync
--locked` puts them there. A cache without them stops the run (exit 1). Every step runs with PATH
and HOME only, never the caller's environment, so uv looks in its default cache under HOME
(`~/.cache/uv` on Linux and macOS). A cache uv was pointed at by an environment variable is
therefore not seen: on a CI runner, setup-uv exports UV_CACHE_DIR for its own cache folder (under
RUNNER_TEMP), so `uv sync --locked` fills that folder, the minimal environment drops the
variable, and the offline install finds an empty cache and no solution. `--cache-dir` names the
cache explicitly (on CI, `--cache-dir "$UV_CACHE_DIR"`, expanded by the shell); this tool reads
no environment variable to find it.

`--deps-online` exists only for such a runner when no `--cache-dir` is given. It installs the
exact, hashed pins from `uv export` (still `--locked`, still `--require-hashes`) from the index,
then installs bindline only from the built wheel file (`--offline --no-deps`). Every other step
stays offline, and the wheel must still be what runs: the check fails if `bindline` imports from
outside the venv. `DIR` must not exist or be empty. Exit 0 ok, 1 a check failed, 2 cannot run.
"""

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from tools.t4 import run

REPO = Path(__file__).resolve().parents[2]
RECEIPT = REPO / "data-manifests" / "t4" / "20261203T235237Z-runner.json"
PYTHON = "3.12"


class WheelCheckError(Exception):
    """A step failed; the message says which and why."""


def _env(venv: Path | None = None) -> dict[str, str]:
    """The only environment any step gets: PATH and HOME, so no PYTHONPATH or other variable of
    the caller can reach a step (a repo `src/` on PYTHONPATH would let the repo stand in for the
    wheel). uv needs HOME for its cache. Built without reading the process environment."""
    uv = shutil.which("uv")
    if uv is None:
        raise WheelCheckError("uv is not on PATH")
    bins = [str(Path(uv).parent), *([str(venv / "bin")] if venv else []), "/usr/bin", "/bin"]
    return {"PATH": ":".join(bins), "HOME": str(Path.home())}


def _run(argv: Sequence[str], cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """The one place a subprocess starts: explicit argv, cwd and environment."""
    return subprocess.run(  # noqa: S603 - fixed argv, no shell, explicit environment
        list(argv), cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def _uv(*args: str, cwd: Path, cache_dir: Path | None = None) -> str:
    """Run `uv` with `args` (and `--cache-dir` when one is given); its output on success, a
    WheelCheckError on a nonzero exit."""
    cache = ["--cache-dir", str(cache_dir)] if cache_dir else []
    done = _run(["uv", *args, *cache], cwd, _env())
    if done.returncode != 0:
        raise WheelCheckError(f"uv {args[0]} failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def build(dist: Path, cache_dir: Path | None = None) -> tuple[Path, Path]:
    """Build the sdist and the wheel into `dist`; both paths."""
    _uv("build", "--offline", "--out-dir", str(dist), cwd=REPO, cache_dir=cache_dir)
    wheels, sdists = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise WheelCheckError(f"expected one wheel and one sdist in {dist}")
    return wheels[0], sdists[0]


def install(
    work: Path, wheel: Path, *, deps_online: bool = False, cache_dir: Path | None = None
) -> Path:
    """A fresh venv in `work` with the wheel and the locked runtime packages.

    The pins are exported with their hashes and installed with `--require-hashes`, offline by
    default, so they come from uv's cache; with `deps_online` they come from the index. bindline
    itself is then installed in a second, `--offline --no-deps` step from the built wheel file,
    in both modes."""
    pins = work / "runtime-requirements.txt"
    _uv("export", "--offline", "--locked", "--no-dev", "--no-default-groups", "--no-emit-project",
        "--output-file", str(pins), cwd=REPO, cache_dir=cache_dir)  # fmt: skip
    venv = work / "venv"
    _uv("venv", "--offline", "--python", PYTHON, str(venv), cwd=work, cache_dir=cache_dir)
    python = venv / "bin" / "python"
    offline = [] if deps_online else ["--offline"]
    _uv("pip", "install", *offline, "--require-hashes", "--python", str(python), "-r", str(pins),
        cwd=work, cache_dir=cache_dir)  # fmt: skip
    _uv("pip", "install", "--offline", "--no-deps", "--python", str(python), str(wheel),
        cwd=work, cache_dir=cache_dir)  # fmt: skip
    return venv


def module_origin(venv: Path) -> str:
    """Where the venv's interpreter imports `bindline` from, under the environment the real run
    gets and without `-I`, so it reports what the real run would load."""
    done = _run(
        [str(venv / "bin" / "python"), "-c", "import bindline; print(bindline.__file__)"],
        venv, _env(venv),
    )  # fmt: skip
    if done.returncode != 0:
        raise WheelCheckError(f"the venv cannot import bindline:\n{done.stderr}")
    return done.stdout.strip()


def installed_run(venv: Path, out: Path) -> dict[str, str]:
    """Run the venv's `bindline check` on the README quickstart; the output files' hashes."""
    where = module_origin(venv)
    if not Path(where).resolve().is_relative_to(venv.resolve()):
        raise WheelCheckError(f"bindline imports from {where}, not from the venv's install")
    argv = run.with_out(run.command((REPO / "README.md").read_text(encoding="utf-8")), out)
    cmd = [str(venv / "bin" / "bindline"), *argv[3:]]  # drop `uv run bindline`
    _run(cmd, REPO, _env(venv))  # the exit code is judged by the hashes, not here
    return run.hashes(out) if out.is_dir() else {}


def verdict(got: dict[str, str], expected: dict[str, str]) -> None:
    """Raise unless every output file's SHA-256 equals the receipt's."""
    if got != expected:
        raise WheelCheckError(
            "the installed wheel's quickstart outputs differ from T4's runner receipt "
            f"({RECEIPT.name}): {sorted(set(got) ^ set(expected))} "
            f"missing or extra; changed: {sorted(k for k in got if got[k] != expected.get(k))}"
        )


def expected_files(receipt: dict[str, Any], readme: str) -> dict[str, str]:
    """The receipt's output hashes, under TT-10's guards: the README's command is the command
    the receipt ran, every run hashed the same files, and those are not empty and include
    `run.REQUIRED`. A WheelCheckError names the guard that failed."""
    runs = receipt.get("runs") or [{}]
    expected: dict[str, str] = runs[0].get("files") or {}
    if not expected:
        raise WheelCheckError(f"{RECEIPT.name} lists no output files")
    if any(r.get("files") != expected for r in runs):
        raise WheelCheckError(f"{RECEIPT.name}: its runs did not all hash the same files")
    if missing := sorted(set(run.REQUIRED) - set(expected)):
        raise WheelCheckError(f"{RECEIPT.name} lacks the required outputs {missing}")
    if " ".join(run.command(readme)) != receipt.get("command"):
        raise WheelCheckError(f"the README's quickstart command is not the one {RECEIPT.name} ran")
    return expected


def check(work: Path, *, deps_online: bool = False, cache_dir: Path | None = None) -> str:
    """The whole check in `work`; a one-line verdict, or WheelCheckError."""
    work = work.resolve()  # uv runs with another cwd
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise WheelCheckError(f"{work} is not empty")
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    expected = expected_files(receipt, (REPO / "README.md").read_text(encoding="utf-8"))
    wheel, _ = build(work / "dist", cache_dir)
    venv = install(work, wheel, deps_online=deps_online, cache_dir=cache_dir)
    got = installed_run(venv, work / "out")
    verdict(got, expected)
    mode = "dependencies from the index" if deps_online else "offline"
    return f"ok: {wheel.name} installed ({mode}); {len(got)} output files equal T4's receipt"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wheel_check", description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="empty or new work folder")
    parser.add_argument("--deps-online", action="store_true", help="see the module docstring")
    parser.add_argument("--cache-dir", type=Path, help="uv's cache folder (default: uv's own)")
    args = parser.parse_args(argv)
    if shutil.which("uv") is None:
        sys.stdout.write("cannot run: uv is not on PATH\n")
        return 2
    try:
        line = check(args.work, deps_online=args.deps_online, cache_dir=args.cache_dir)
        sys.stdout.write(line + "\n")
    except (WheelCheckError, subprocess.CalledProcessError) as exc:
        sys.stdout.write(f"FAIL: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
