"""The wheel installs offline and reproduces T4's quickstart hashes (S16-4, ADR-0038). ID TT-11.

Builds the wheel, installs it into a fresh venv with `uv pip install --offline` (dependencies from
uv's local cache, no network) and runs the installed `bindline check` on the quickstart. The
cache is filled by `uv sync --locked`, the first step of the local loop. On a CI runner whose
cache the steps cannot see (setup-uv's UV_CACHE_DIR, which the steps' PATH-and-HOME environment
drops), the offline resolution finds no solution; the test then reruns once with `deps_online`
(only the hashed, pinned dependencies from the index) and the assertions are the same.

The mode is made visible by a warning, `TT-11 mode: deps-online`, emitted only on that fallback
and let through to pytest's warnings summary. A warning, not a failure: the strict form (fail
on a fallback unless CI says its cache is unseen) needs CI to pass a flag or `--cache-dir`, a
`.github` change outside this test; until then a failing TT-11 would stop every CI run.
"""

import json
import re
import subprocess
import sys
import warnings
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest
from tools.release import wheel_check


class Recorder:
    """Wraps `wheel_check._run`, keeping every (argv, env) it is given."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[tuple[list[str], dict[str, str]]] = []
        real = wheel_check._run

        def record(
            argv: Sequence[str], cwd: Path, env: dict[str, str]
        ) -> subprocess.CompletedProcess[str]:
            self.calls.append((list(argv), dict(env)))
            return real(argv, cwd, env)

        monkeypatch.setattr(wheel_check, "_run", record)


def run_with_fallback(work: Path) -> tuple[str, Path]:
    """The offline check; only when it fails for want of an offline resolution (a pruned uv
    cache), once more with `deps_online`. The mode that ran, and its work folder."""
    try:
        wheel_check.check(work / "offline")
    except wheel_check.WheelCheckError as exc:
        if "No solution found" not in str(exc):
            raise
        wheel_check.check(work / "online", deps_online=True)
        warnings.warn("TT-11 mode: deps-online (the offline install found no solution)",
                      UserWarning, stacklevel=2)  # fmt: skip
        return "deps-online", (work / "online").resolve()
    return "offline", (work / "offline").resolve()


@pytest.mark.filterwarnings("always:TT-11 mode")  # shown in the summary, not raised
def test_tt11_the_wheel_installs_and_runs_from_the_venv_not_the_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(wheel_check.REPO / "src"))  # must never reach a step
    recorder = Recorder(monkeypatch)
    mode, work = run_with_fallback(tmp_path)
    sys.stdout.write(f"TT-11 mode: {mode}\n")
    venv = work / "venv"
    calls = list(recorder.calls)  # the check's own steps, before this test probes the venv
    origin = Path(wheel_check.module_origin(venv)).resolve()
    assert origin.is_relative_to(venv.resolve())  # in both modes
    assert not origin.is_relative_to(wheel_check.REPO / "src")
    assert calls
    assert all(set(env) == {"PATH", "HOME"} for _, env in calls)  # nothing leaks
    last = calls[-1][0]  # the real run is the venv's script, not `uv run bindline`
    assert last[0] == str(venv / "bin" / "bindline")
    assert last[1] == "check"
    online = [a for a, _ in calls if a[0] == "uv" and "--offline" not in a]
    if mode == "offline":
        assert not online
    else:
        assert len(online) == 1  # only the pinned-dependency fetch
        assert online[0][1:3] == ["pip", "install"]
        assert "--require-hashes" in online[0]
        assert str(wheel_check.REPO) not in " ".join(online[0])


def fake_steps(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replace `_uv`; every uv call's arguments, in order."""
    seen: list[list[str]] = []

    def fake_uv(*args: str, cwd: Path, cache_dir: Path | None = None) -> str:
        del cwd, cache_dir
        seen.append(list(args))
        return ""

    monkeypatch.setattr(wheel_check, "_uv", fake_uv)
    return seen


def test_tt11_every_uv_step_of_the_default_run_is_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = fake_steps(monkeypatch)
    wheel = tmp_path / "bindline-0.1.0-py3-none-any.whl"
    wheel_check.install(tmp_path, wheel)
    assert {a[0] for a in seen} == {"export", "venv", "pip"}
    assert all("--offline" in a for a in seen)
    export = next(a for a in seen if a[0] == "export")
    assert "--no-hashes" not in export  # the pins carry their hashes
    first, second = (a for a in seen if a[0] == "pip")
    assert first[1] == "install"
    assert {"--require-hashes", "-r"} <= set(first)
    assert str(wheel) not in first
    assert {"--offline", "--no-deps"} <= set(second)
    assert second[-1] == str(wheel)


def test_tt11_deps_online_takes_only_the_pins_from_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = fake_steps(monkeypatch)
    wheel = tmp_path / "bindline-0.1.0-py3-none-any.whl"
    wheel_check.install(tmp_path, wheel, deps_online=True)
    assert all("--offline" in a for a in seen if a[0] in {"export", "venv"})
    first, second = (a for a in seen if a[0] == "pip")
    assert "--offline" not in first
    assert {"--require-hashes", "-r"} <= set(first)
    assert str(wheel) not in first  # bindline itself never comes from the index
    assert {"--offline", "--no-deps"} <= set(second)
    assert second[-1] == str(wheel)
    assert "-r" not in second


def test_tt11_a_given_cache_dir_reaches_every_uv_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    argvs: list[list[str]] = []

    def fake_run(
        argv: Sequence[str], cwd: Path, env: dict[str, str]
    ) -> subprocess.CompletedProcess[str]:
        del cwd
        assert set(env) == {"PATH", "HOME"}  # named on the command line, not in the environment
        argvs.append(list(argv))
        return subprocess.CompletedProcess(list(argv), 0, "", "")

    monkeypatch.setattr(wheel_check, "_run", fake_run)
    cache = tmp_path / "uv-cache"
    wheel_check.install(tmp_path, tmp_path / "bindline-0.1.0-py3-none-any.whl", cache_dir=cache)
    assert len(argvs) == 4
    assert all(a[0] == "uv" and a[-2:] == ["--cache-dir", str(cache)] for a in argvs)


def test_tt11_main_passes_cache_dir_to_the_install_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`main --cache-dir` reaches every uv step, the two installs included, through `check`. A
    recording runner stands in for every subprocess, so nothing runs and nothing is fetched."""
    argvs: list[list[str]] = []

    def fake_run(
        argv: Sequence[str], cwd: Path, env: dict[str, str]
    ) -> subprocess.CompletedProcess[str]:
        del cwd, env
        argvs.append(list(argv))
        out = ""
        if argv[:2] == ["uv", "build"]:  # the one wheel and one sdist `build` looks for
            dist = Path(argv[argv.index("--out-dir") + 1])
            dist.mkdir(parents=True, exist_ok=True)
            for name in ("bindline-0.0.0-py3-none-any.whl", "bindline-0.0.0.tar.gz"):
                (dist / name).write_bytes(b"")
        elif argv[1:2] == ["-c"]:  # module_origin: report an import from inside the venv
            out = str(Path(argv[0]).parents[1] / "lib" / "bindline" / "__init__.py") + "\n"
        return subprocess.CompletedProcess(list(argv), 0, out, "")

    monkeypatch.setattr(wheel_check, "_run", fake_run)
    cache = tmp_path / "uv-cache"
    code = wheel_check.main(["--work", str(tmp_path / "work"), "--cache-dir", str(cache)])
    assert code == 1  # no outputs were made, so the hashes differ: every step before it ran
    assert "differ from T4's runner receipt" in capsys.readouterr().out
    uv = [a for a in argvs if a[0] == "uv"]
    assert [a[1] for a in uv] == ["build", "export", "venv", "pip", "pip"]
    assert all(a[-2:] == ["--cache-dir", str(cache)] for a in uv)
    installs = [a for a in uv if a[1:3] == ["pip", "install"]]
    assert len(installs) == 2
    assert "--require-hashes" in installs[0]
    assert "--no-deps" in installs[1]


def receipt_and_readme() -> tuple[dict[str, object], str]:
    readme = (wheel_check.REPO / "README.md").read_text(encoding="utf-8")
    return json.loads(wheel_check.RECEIPT.read_text(encoding="utf-8")), readme


def test_tt11_the_tool_applies_tt10s_guards_to_the_receipt() -> None:
    receipt, readme = receipt_and_readme()
    runs = receipt["runs"]
    assert isinstance(runs, list)
    files = runs[0]["files"]
    assert wheel_check.expected_files(receipt, readme) == files
    empty = receipt | {"runs": [r | {"files": {}} for r in runs]}
    first = next(iter(files))
    unequal = receipt | {"runs": [runs[0], runs[1] | {"files": files | {first: "0" * 64}}]}
    required = {k: v for k, v in files.items() if k != "receipt.json"}
    short = receipt | {"runs": [r | {"files": required} for r in runs]}
    for bad, message in [(empty, "lists no output files"),
                         (receipt | {"runs": []}, "lists no output files"),
                         (unequal, "did not all hash the same files"),
                         (short, "lacks the required outputs ['receipt.json']"),
                         (receipt | {"command": "uv run bindline check other"},
                          "not the one")]:  # fmt: skip
        with pytest.raises(wheel_check.WheelCheckError, match=re.escape(message)):
            wheel_check.expected_files(bad, readme)
    with pytest.raises(wheel_check.WheelCheckError, match="not the one"):
        wheel_check.expected_files(receipt, readme.replace("--as-of 2026-12-01", "--as-of 2027"))


def fails_with(work: Path, message: str) -> None:
    """`check` raises `message`; offline first, and on a pruned cache once more with deps online."""
    with pytest.raises(wheel_check.WheelCheckError) as info:
        wheel_check.check(work / "offline")
    if "No solution found" in str(info.value):
        with pytest.raises(wheel_check.WheelCheckError, match=message):
            wheel_check.check(work / "online", deps_online=True)
    else:
        assert message in str(info.value)


def test_tt11_a_changed_hash_in_the_receipt_fails_the_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = json.loads(wheel_check.RECEIPT.read_text(encoding="utf-8"))
    name = next(iter(receipt["runs"][0]["files"]))
    for each in receipt["runs"]:  # every run, so TT-10's equal-runs guard passes
        each["files"][name] = "0" * 64
    copied = tmp_path / "receipt.json"
    copied.write_text(json.dumps(receipt), encoding="utf-8")
    monkeypatch.setattr(wheel_check, "RECEIPT", copied)
    fails_with(tmp_path / "work", "differ from T4's runner receipt")


def test_tt11_a_bindline_imported_from_outside_the_venv_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_copy = str(wheel_check.REPO / "src" / "bindline" / "__init__.py")
    monkeypatch.setattr(wheel_check, "module_origin", lambda _venv: repo_copy)
    fails_with(tmp_path / "work", "not from the venv")


def test_tt11_refuses_a_work_folder_that_is_not_empty(tmp_path: Path) -> None:
    (tmp_path / "stray").write_text("x", encoding="utf-8")
    with pytest.raises(wheel_check.WheelCheckError, match="not empty"):
        wheel_check.check(tmp_path)


def test_tt11_a_failing_uv_step_is_reported(tmp_path: Path) -> None:
    with pytest.raises(wheel_check.WheelCheckError, match="uv venv failed"):
        wheel_check._uv("venv", "--offline", "--python", "0.0.0-no-such", "v", cwd=tmp_path)


def test_tt11_main_reports_failure_with_exit_1(tmp_path: Path) -> None:
    (tmp_path / "stray").write_text("x", encoding="utf-8")
    assert wheel_check.main(["--work", str(tmp_path)]) == 1


def test_tt11_wheel_holds_the_package_and_licence(tmp_path: Path) -> None:
    wheel, sdist = wheel_check.build(tmp_path / "dist")
    with zipfile.ZipFile(wheel) as archive:
        names = "\n".join(archive.namelist())
    assert "bindline/cli.py" in names
    assert "bindline/py.typed" in names
    assert "LICENSE" in names
    assert sdist.name.endswith(".tar.gz")
