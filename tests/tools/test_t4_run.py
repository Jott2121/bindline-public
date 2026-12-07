"""The T4 runner (`tools/t4/run.py`; T4 as A-0006 Change 4 reads it). IDs TT-01..TT-09. The gate
runs in process on copies of the quickstart; no GitHub job and no second machine is used here."""

import contextlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tools.t4 import run

from bindline.cli import main as bindline

REPO = Path(__file__).resolve().parents[2]
GIT = ["git", "-c", "user.name=t4", "-c", "user.email=t4@example.invalid",
       "-c", "commit.gpgsign=false"]  # fmt: skip
IMAGE = "ubuntu-24.04 20261201.1"


def clones(tmp_path: Path) -> tuple[Path, Path]:
    """Two installed clones of one commit holding the README and the quickstart. The origin
    checkout, `tmp_path / "origin"`, is the third checkout the guard reads (ORIGIN)."""
    origin = tmp_path / "origin"
    (origin / "examples").mkdir(parents=True)
    shutil.copy(REPO / "README.md", origin / "README.md")
    shutil.copy(REPO / "uv.lock", origin / "uv.lock")
    shutil.copytree(REPO / "examples" / "quickstart", origin / "examples" / "quickstart")
    (origin / ".gitignore").write_text(".venv/\nout/\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "t4"]):
        subprocess.run([*GIT, *args], cwd=origin, check=True)  # noqa: S603
    pair = []
    for name in ("a", "b"):
        subprocess.run([*GIT, "clone", "-q", str(origin), str(tmp_path / name)], check=True)  # noqa: S603
        installed(tmp_path / name)
        pair.append(tmp_path / name)
    return pair[0], pair[1]


def installed(clone: Path) -> None:
    (clone / ".venv").mkdir()
    (clone / ".venv" / "pyvenv.cfg").write_text("", encoding="utf-8")  # as uv sync leaves it


def in_process(clone: Path, argv: list[str]) -> int:
    assert argv[:4] == ["uv", "run", "bindline", "check"]  # the README's command, as written
    with contextlib.chdir(clone):
        return bindline(argv[3:])


def test_tt01_the_command_is_the_readmes_with_only_out_changed() -> None:
    argv = run.command((REPO / "README.md").read_text(encoding="utf-8"))
    assert argv[:4] == ["uv", "run", "bindline", "check"]
    assert argv[argv.index("--as-of") + 1] == "2026-12-01T00:00:00Z"
    changed = run.with_out(argv, Path("/x/t4-out-1"))
    assert [a for a, b in zip(argv, changed, strict=True) if a != b] == ["out"]
    with pytest.raises(run.RefusedError):
        run.command("no command here\n")


def test_tt02_the_runner_passes_six_identical_runs_and_takes_the_third_smallest_time(
    tmp_path: Path,
) -> None:
    first, second = clones(tmp_path)
    receipt = run.runner(first, second, IMAGE, in_process, tmp_path / "origin")
    assert (len(receipt["runs"]), receipt["passed"], receipt["hashes_equal"]) == (6, True, True)
    assert set(receipt["runs"][0]["files"]) == set(run.REQUIRED)
    times = sorted(r["seconds"] for r in receipt["runs"][:5])
    assert receipt["median_seconds"] == times[2]
    assert {r["exit"] for r in receipt["runs"]} == {20}  # the quickstart blocks by design


def test_tt03_a_changed_byte_or_a_missing_file_fails(tmp_path: Path) -> None:
    first, second = clones(tmp_path)
    calls: list[int] = []

    def drifting(clone: Path, argv: list[str]) -> int:
        code = in_process(clone, argv)
        calls.append(code)
        out = Path(argv[argv.index("--out") + 1])
        if len(calls) == 4:
            (out / "receipt.json").write_text("{}", encoding="utf-8")
        if len(calls) == 6:
            (out / "blocked_claims.html").unlink()
        return code

    receipt = run.runner(first, second, IMAGE, drifting, tmp_path / "origin")
    assert (receipt["hashes_equal"], receipt["required_files_present"]) == (False, False)
    assert not receipt["passed"]
    assert receipt["runs"][5]["missing"] == ["blocked_claims.html"]


def test_tt04_the_second_machine_must_match_the_runner(tmp_path: Path) -> None:
    first, second = clones(tmp_path)
    theirs = run.runner(first, second, IMAGE, in_process, tmp_path / "origin")
    vm = tmp_path / "vm"
    subprocess.run([*GIT, "clone", "-q", str(tmp_path / "origin"), str(vm)], check=True)  # noqa: S603
    installed(vm)
    assert run.machine(vm, theirs, in_process, tmp_path / "origin")["passed"]
    shutil.rmtree(vm / "t4-out-1")
    changed = json.loads(json.dumps(theirs))
    changed["runs"][0]["files"]["receipt.json"] = "0" * 64
    assert not run.machine(vm, changed, in_process, tmp_path / "origin")["passed"]
    shutil.rmtree(vm / "t4-out-1")
    with pytest.raises(run.RefusedError, match="commit"):
        run.machine(vm, changed | {"commit": "f" * 40}, in_process, tmp_path / "origin")


def test_tt05_dirty_or_mismatched_clones_and_other_images_are_refused(tmp_path: Path) -> None:
    first, second = clones(tmp_path)
    with pytest.raises(run.RefusedError, match="image"):
        run.runner(first, second, "ubuntu-22.04 20261201.1", in_process, tmp_path / "origin")
    with pytest.raises(run.RefusedError, match="image"):
        run.runner(
            first, second, "ubuntu-24.04 ", in_process, tmp_path / "origin"
        )  # no version (#209 B-4)
    (second / "stray.txt").write_text("x", encoding="utf-8")
    with pytest.raises(run.RefusedError, match="clean"):
        run.runner(first, second, IMAGE, in_process, tmp_path / "origin")
    (second / "stray.txt").unlink()
    (second / "README.md").write_text("changed\n", encoding="utf-8")
    subprocess.run([*GIT, "commit", "-qam", "other"], cwd=second, check=True)  # noqa: S603
    with pytest.raises(run.RefusedError, match="different commits"):
        run.runner(first, second, IMAGE, in_process, tmp_path / "origin")


def test_tt06_the_guard_runs_first_and_a_receipt_is_never_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []

    def guard(test_id: str, _root: Path | None = None) -> str:
        calls.append(test_id)
        raise SystemExit(3)

    monkeypatch.setattr("bindline.prereg.guard.require_frozen", guard)
    with pytest.raises(SystemExit) as stopped:
        run.main([])
    assert (stopped.value.code, calls) == (3, ["T4"])
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda *_a: "prereg-test")
    first, second = clones(tmp_path)
    monkeypatch.setattr(run, "ROOT", tmp_path / "origin")  # the third, guarded checkout
    receipt = tmp_path / "runner.json"
    args = ["runner", "--first", str(first), "--second", str(second), "--image", IMAGE,
            "--receipt", str(receipt)]  # fmt: skip
    assert run.main(args, in_process) == 0
    assert json.loads(receipt.read_text("utf-8"))["tag"] == "prereg-test"
    assert run.main(args, in_process) == 4  # the receipt exists, so nothing runs
    assert "already exists" in capsys.readouterr().out


def test_tt07_stray_outputs_relative_paths_failed_receipts_and_other_commits_are_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = clones(tmp_path)
    (first / "out").mkdir()  # an earlier run's output, ignored by git (#209 B-2)
    (first / "out" / "receipt.json").write_text("{}", encoding="utf-8")
    with pytest.raises(run.RefusedError, match="clean"):
        run.runner(first, second, IMAGE, in_process, tmp_path / "origin")
    shutil.rmtree(first / "out")
    with pytest.raises(run.RefusedError, match="guarded"):
        run.runner(first, second, IMAGE, in_process, REPO)  # the guard checked another commit
    monkeypatch.chdir(tmp_path)  # relative clone paths resolve (#209 B-3)
    theirs = run.runner(Path("a"), Path("b"), IMAGE, in_process, tmp_path / "origin")
    assert theirs["passed"]
    assert theirs["uv_lock_sha256"]
    assert theirs["python"]
    vm = tmp_path / "vm"
    subprocess.run([*GIT, "clone", "-q", str(first), str(vm)], check=True)  # noqa: S603
    installed(vm)
    for bad in ({"role": "machine"}, {"hashes_equal": False}, {"passed": False}, {"passed": 1}):
        with pytest.raises(run.RefusedError, match="equal hashes"):  # (#209 B-5, minor 3)
            run.machine(vm, theirs | bad, in_process, tmp_path / "origin")
    with pytest.raises(run.RefusedError, match="command"):
        run.machine(
            vm, theirs | {"command": "uv run bindline check other"}, in_process, tmp_path / "origin"
        )
    with pytest.raises(run.RefusedError, match="already exists"):
        run.one_run(first, run.command((first / "README.md").read_text("utf-8")),
                    first / "t4-out-1", in_process)  # fmt: skip


def test_tt08_the_median_must_be_under_the_budget() -> None:
    files = dict.fromkeys(run.REQUIRED, "0")
    runs = [{"seconds": s, "exit": 20, "files": files, "missing": []}
            for s in (9.0, 12.0, 10.0, 3.0, 11.0, 1.0)]  # fmt: skip
    verdict = run.judge(runs)
    assert (verdict["median_seconds"], verdict["passed"]) == (10.0, False)
    runs[2]["seconds"] = 9.9
    assert run.judge(runs)["passed"]


def test_tt09_the_guard_runs_from_a_third_installed_checkout_on_a_t4_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    first, second = clones(tmp_path)
    origin = tmp_path / "origin"
    with pytest.raises(run.RefusedError, match="third checkout"):  # (#209 minor 1)
        run.runner(first, second, IMAGE, in_process, first)
    shutil.rmtree(second / ".venv")
    with pytest.raises(run.RefusedError, match="not installed"):  # (#209 minor 5)
        run.runner(first, second, IMAGE, in_process, origin)
    installed(second)
    theirs = run.runner(first, second, IMAGE, in_process, origin)
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda *_a: "prereg-test")
    monkeypatch.setattr(run, "ROOT", origin)
    vm = tmp_path / "vm"
    subprocess.run([*GIT, "clone", "-q", str(origin), str(vm)], check=True)  # noqa: S603
    installed(vm)
    for n, bad in enumerate(([], theirs | {"tag": "prereg-other"}, theirs | {"test": "T6"})):
        path = tmp_path / f"theirs-{n}.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        args = ["machine", "--clone", str(vm), "--runner-receipt", str(path),
                "--receipt", str(tmp_path / f"vm-{n}.json")]  # fmt: skip
        assert run.main(args, in_process) == 4  # (#209 minors 3 and 6)
    assert "not a T4 receipt" in capsys.readouterr().out
    good = tmp_path / "theirs.json"
    good.write_text(json.dumps(theirs | {"test": "T4", "tag": "prereg-test"}), encoding="utf-8")
    args = ["machine", "--clone", str(vm), "--runner-receipt", str(good),
            "--receipt", str(tmp_path / "vm.json")]  # fmt: skip
    assert run.main(args, in_process) == 0
