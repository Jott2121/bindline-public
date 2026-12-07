"""T4: reproducibility and runtime of the gate quickstart (`prereg/T4-repro-runtime.md`, as A-0006
Change 4 reads it: one demo, the quickstart command in `README.md`, median below 10 s).

    uv run --locked python -m tools.t4.run runner --first A --second B --image VERSION \
        --receipt data-manifests/t4/<utc>-runner.json
    uv run --locked python -m tools.t4.run machine --clone C --runner-receipt R \
        --receipt data-manifests/t4/<utc>-machine.json

`runner` is for the reference machine, a GitHub-hosted `ubuntu-24.04` job started by hand. In two
fresh clones of one commit, each already installed with `uv sync --locked`, it runs the README's
command 5 times in a row in the first clone, every run timed and counted, and once in the second.
Each run gets its own `--out` that does not yet exist, the one argument changed. The median is the
third-smallest time. A pass needs the median below 10 s, the three required files after every run,
and the same file names and SHA-256 of every output file in all 6 runs.

`machine` is for the second machine, the cloud session VM (A-0006 Change 4). It runs the command
once in a fresh clone at the runner receipt's commit. Its output hashes must equal the runner's,
and this is decisive; its time is reported only.

The first call is the runner guard, `require_frozen("T4", ROOT)` (COMMON §2), which exits 3. The run
refuses (exit 4): clones holding anything but their installed `.venv/` (an earlier run's output or
cache included), at different commits, or not at the guarded checkout's commit; a runner image not
named `ubuntu-24.04 <version>`; and, on the second machine, a runner receipt without equal hashes.
Run it from a checkout other than the clones it times: importing it writes `__pycache__` into its
own checkout. Receipts record the `uv.lock` hash and the uv, Python and host versions, and are
never overwritten. Exit 0 on a pass, 1 on a fail.
"""

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ("blocked_claims.csv", "blocked_claims.html", "receipt.json")  # A-0006 Change 4
BUDGET_S, TIMED, IMAGE = 10.0, 5, "ubuntu-24.04"  # T4 Threshold (S budget) and Analysis
Execute = Callable[[Path, list[str]], int]  # run argv in a clone; its exit code
Result = dict[str, Any]


class RefusedError(Exception):
    """A run that must not start (exit 4)."""


def command(readme: str) -> list[str]:
    """The quickstart command's argv from the README's first `uv run bindline check` block."""
    match = re.search(r"^uv run bindline check (?:[^\n]*\\\n)*[^\n]*$", readme, re.MULTILINE)
    if match is None:
        raise RefusedError("README.md names no `uv run bindline check` command")
    argv = match.group(0).replace("\\\n", " ").split()
    if argv.count("--out") != 1 or argv.count("--as-of") != 1:
        raise RefusedError("the README command must give --as-of and --out once each")
    return argv


def with_out(argv: Sequence[str], out: Path) -> list[str]:
    """The command with its `--out` value replaced: the one argument a run changes (T4 Data)."""
    at = list(argv).index("--out")
    return [*argv[: at + 1], str(out), *argv[at + 2 :]]


def execute(clone: Path, argv: list[str]) -> int:
    """Run the README command as written, in `clone`."""
    return subprocess.run(argv, cwd=clone, check=False).returncode  # noqa: S603 - README's command


def hashes(out: Path) -> dict[str, str]:
    """Every file under `out`, none excluded (T4 Data), by its relative path."""
    return {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(out.rglob("*")) if p.is_file()}  # fmt: skip


def one_run(clone: Path, argv: Sequence[str], out: Path, run: Execute) -> Result:
    if out.exists():
        raise RefusedError(f"{out} already exists")
    start = time.perf_counter()
    code = run(clone, with_out(argv, out))
    seconds = time.perf_counter() - start
    files = hashes(out) if out.is_dir() else {}
    return {"seconds": round(seconds, 4), "exit": code, "files": files,
            "missing": [f for f in REQUIRED if f not in files]}  # fmt: skip


def judge(runs: Sequence[Result]) -> Result:
    """The runner's verdict: median of the first clone's timed runs, required files, hashes."""
    timed = [r["seconds"] for r in runs[:TIMED]]
    median = sorted(timed)[TIMED // 2]  # the third-smallest of five (T4 Analysis)
    same = all(r["files"] == runs[0]["files"] for r in runs)
    complete = not any(r["missing"] for r in runs)
    return {"median_seconds": median, "within_budget": median < BUDGET_S,
            "exits": sorted({r["exit"] for r in runs}),  # reported, not judged
            "required_files_present": complete, "hashes_equal": same,
            "passed": median < BUDGET_S and complete and same}  # fmt: skip


def _git(clone: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=clone, capture_output=True, check=False)  # noqa: S603, S607
    if done.returncode != 0:
        raise RefusedError(f"git {args[0]} failed in {clone}")
    return done.stdout.decode().strip()


def clean_commit(clone: Path) -> str:
    """The clone's commit, if nothing tracked, untracked or ignored is in it but the installed
    environment, so no output or cache of an earlier run is present (T4 Data; Fable #209 B-2)."""
    found = _git(clone, "status", "--porcelain", "--ignored", "--untracked-files=normal")
    if [line for line in found.splitlines() if line != "!! .venv/"]:
        raise RefusedError(f"{clone} is not a clean clone")
    if not (clone / ".venv").is_dir():  # installed with uv sync --locked (#209 minor 5)
        raise RefusedError(f"{clone} is not installed: no .venv/")
    return _git(clone, "rev-parse", "HEAD")


def guarded(root: Path, commit: str) -> None:
    """The guard ran on `root`, so `root` must be the commit the clones hold (#209 B-1)."""
    if _git(root, "rev-parse", "HEAD") != commit:
        raise RefusedError("the clones are not at the guarded checkout's commit")


def software(root: Path) -> Result:
    """What the run ran on: the lock file's hash, and the uv, Python and host versions."""
    uv = subprocess.run(["uv", "--version"], capture_output=True, check=False)  # noqa: S607
    if uv.returncode != 0 or not uv.stdout.strip():
        raise RefusedError("uv --version gave no version")  # (#209 minor 2)
    return {"uv_lock_sha256": hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest(),
            "uv": uv.stdout.decode().strip(), "python": sys.version.split()[0],
            "host": platform.platform()}  # fmt: skip


def runner(first: Path, second: Path, image: str, run: Execute, root: Path | None = None) -> Result:
    root = (root or ROOT).resolve()
    first, second = first.resolve(), second.resolve()  # #209 B-3
    if root in (first, second):  # importing this module writes __pycache__ into its checkout
        raise RefusedError("run from a third checkout, not from a timed clone (#209 minor 1)")
    tools = software(root)  # before any run (#209 minor 2)
    commit = clean_commit(first)
    if clean_commit(second) != commit:
        raise RefusedError("the two clones are at different commits")
    guarded(root, commit)
    if not re.fullmatch(rf"{re.escape(IMAGE)} \S+", image):  # the name, then its version (B-4)
        raise RefusedError(f"the runner image must be '{IMAGE} <version>', not {image!r}")
    argv = command((first / "README.md").read_text("utf-8"))
    runs = [one_run(first, argv, first / f"t4-out-{i}", run) for i in range(1, TIMED + 1)]
    runs.append(one_run(second, argv, second / "t4-out-1", run))
    return {"role": "runner", "commit": commit, "image": image, "command": " ".join(argv),
            "runs": runs, **tools, **judge(runs)}  # fmt: skip


def machine(clone: Path, runner_receipt: Result, run: Execute, root: Path | None = None) -> Result:
    root, clone = (root or ROOT).resolve(), clone.resolve()
    if root == clone:
        raise RefusedError("run from a second checkout, not from the timed clone (#209 minor 1)")
    tools = software(root)
    passed = runner_receipt.get("passed") is True  # a passed run only (#209 minor 3)
    if (
        runner_receipt.get("role") != "runner"
        or not runner_receipt.get("hashes_equal")
        or not passed
    ):
        raise RefusedError("the runner receipt is not a passed runner's with equal hashes (B-5)")
    commit = clean_commit(clone)
    if commit != runner_receipt["commit"]:
        raise RefusedError("the clone is not at the runner receipt's commit")
    guarded(root, commit)
    argv = command((clone / "README.md").read_text("utf-8"))
    if " ".join(argv) != runner_receipt["command"]:
        raise RefusedError("the README command differs from the runner's")
    result = one_run(clone, argv, clone / "t4-out-1", run)
    equal = result["files"] == runner_receipt["runs"][0]["files"]
    return {"role": "machine", "commit": commit, "command": " ".join(argv), "runs": [result],
            **tools, "hashes_equal_runner": equal,
            "passed": equal and not result["missing"]}  # fmt: skip


def write(path: Path, receipt: Result) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:  # never overwrite a receipt
        f.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def main(argv: list[str] | None = None, run: Execute = execute) -> int:
    from bindline.prereg.guard import require_frozen  # noqa: PLC0415 - first call of the run

    tag = require_frozen("T4", ROOT)
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    modes = parser.add_subparsers(dest="mode", required=True)
    first = modes.add_parser("runner", help="the reference machine's runs")
    first.add_argument("--first", type=Path, required=True)
    first.add_argument("--second", type=Path, required=True)
    first.add_argument("--image", required=True, help="the runner image name and version")
    second = modes.add_parser("machine", help="the second machine's run")
    second.add_argument("--clone", type=Path, required=True)
    second.add_argument("--runner-receipt", type=Path, required=True)
    for mode in (first, second):
        mode.add_argument("--receipt", type=Path, required=True, help="a new file")
    args = parser.parse_args(argv)
    try:
        if args.receipt.exists():
            raise RefusedError(f"{args.receipt} already exists")
        if args.mode == "runner":
            receipt = runner(args.first, args.second, args.image, run)
        else:
            data = args.runner_receipt.read_bytes()
            theirs = json.loads(data)
            if not isinstance(theirs, dict) or (theirs.get("test"), theirs.get("tag")) != (
                "T4", tag):  # (#209 minors 3 and 6)  # fmt: skip
                raise RefusedError("the runner receipt is not a T4 receipt under this tag")
            receipt = machine(args.clone, theirs, run)
            receipt["runner_receipt_sha256"] = hashlib.sha256(data).hexdigest()
    except (RefusedError, OSError, ValueError, KeyError) as exc:
        sys.stdout.write(f"T4 refused: {exc}\n")
        return 4
    receipt |= {"test": "T4", "tag": tag, "utc": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}
    write(args.receipt, receipt)
    sys.stdout.write(f"T4 {args.mode} {'pass' if receipt['passed'] else 'FAIL'}: {args.receipt}\n")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
