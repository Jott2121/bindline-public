"""The T6(i) runner (`docs/t6/t6i-generator-design.md`, Part 4): the seed guard, the scoring, the
CI invariant counts and the guard order. IDs TR-01..TR-12. Development seeds only, below 5000;
the frozen seed block is never written here: the guard's tests pass a development base."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from tools.t6 import run

DEV = 1000  # a development base: run k is 1000 + 100k + j


def block(k: int, base: int = DEV) -> list[int]:
    return [base + 100 * k + j for j in range(1, 51)]


def test_tr01_the_seed_guard_takes_only_run_ks_block_once() -> None:
    assert run.check_seeds(block(1), set(), DEV) == 1
    assert run.check_seeds(block(9), set(block(1)), DEV) == 9
    refused = {
        "short": block(1)[:49],
        "repeated seed": [*block(1)[:49], block(1)[0]],
        "out of order": block(1)[::-1],
        "k = 0": block(0),
        "k = 10": block(10),
        "shifted": [s + 1 for s in block(1)],
    }
    for name, seeds in refused.items():
        with pytest.raises(run.RefusedError):
            run.check_seeds(seeds, set(), DEV)
        assert name
    with pytest.raises(run.RefusedError, match="earlier run"):
        run.check_seeds(block(2), {block(2)[7]}, DEV)


def truth(kind: int, expected: str, planted: list[list[str]], lines: list[int]) -> run.Result:
    return {"seed": 1101, "class": kind, "expected": expected, "planted": planted, "lines": lines}


CELL = ["BU-A", "EU", "recon", "analyst", "2027-Q1"]
OTHER = ["BU-A", "NA", "triage", "lead", "2027-Q1"]


def line(severity: str, cell: list[str]) -> dict[str, str]:
    return {"severity": severity, **dict(zip(run.KEYS, cell, strict=True))}


def test_tr02_scoring_follows_the_frozen_definitions() -> None:
    caught = run.score(truth(1, "BLOCK", [CELL], [3]), 20, "", [line("BLOCK", CELL)])
    assert (caught["caught"], caught["false_blocks"], caught["false_flags"]) == (True, [], [])
    outside = run.score(truth(1, "BLOCK", [CELL], [3]), 20, "",
                        [line("BLOCK", CELL), line("BLOCK", OTHER)])  # fmt: skip
    assert (outside["caught"], outside["false_blocks"]) == (True, [OTHER])
    flag_only = run.score(truth(2, "BLOCK", [CELL], [3]), 10, "", [line("FLAG", CELL)])
    assert not flag_only["caught"]  # a FLAG is never a catch, except class 4
    k3 = run.score(truth(4, "FLAG", [CELL], [3]), 10, "", [line("FLAG", CELL)])
    assert (k3["caught"], k3["action"]) == (True, "FLAG")
    defect_flag = run.score(truth(1, "BLOCK", [CELL], [3]), 20, "",
                            [line("BLOCK", CELL), line("FLAG", OTHER)])  # fmt: skip
    assert defect_flag["false_flags"] == []  # false flags are counted on clean plans only
    clean = run.score(truth(0, "PASS", [], []), 20, "", [line("FLAG", OTHER), line("BLOCK", CELL)])
    assert (clean["caught"], clean["false_flags"], clean["false_blocks"]) == (False, [OTHER],
                                                                              [CELL])  # fmt: skip
    said = "REFUSE line 4 column claim_owner: not a role\n"
    assert run.score(truth(8, "REFUSE", [CELL], [4]), 30, said, [])["caught"]
    assert not run.score(truth(8, "REFUSE", [CELL], [5]), 30, said, [])["caught"]
    assert not run.score(truth(8, "REFUSE", [CELL], [4]), 20, said, [])["caught"]
    assert run.score(truth(1, "BLOCK", [CELL], [3]), 2, "", [])["action"] == "exit 2"
    for code in (30, 2, run.CRASH):  # a clean plan that does not pass is a false block (#205 B-1)
        refused = run.score(truth(0, "PASS", [], []), code, "", [])
        assert len(refused["false_blocks"]) == 1
    assert run.score(truth(0, "PASS", [], []), run.CRASH, "", [])["action"] == "crash"
    crash = run.score(truth(1, "BLOCK", [CELL], [3]), run.CRASH, "", [line("BLOCK", CELL)])
    assert not crash["caught"]  # a crash after writing its outputs is never a catch (#205 m-6)


LOG = """2026-12-01T09:59:00.0Z tests/unit/test_gate_plan.py::test_gp06_z:
2026-12-01T09:59:00.0Z     - 900 passing, 0 failing, and 0 invalid test cases
2026-12-01T09:59:59.0Z ##[group]Run uv run pytest -q x --hypothesis-show-statistics
2026-12-01T10:00:00.1Z tests/unit/test_gate_invariants.py::test_gi01_x:
2026-12-01T10:00:00.1Z
2026-12-01T10:00:00.1Z   - during generate phase (2.97 seconds):
2026-12-01T10:00:00.1Z     - 200 passing, 0 failing, and 45 invalid test cases
2026-12-01T10:00:00.2Z tests/unit/test_gate_invariants.py::test_gi02_y:
2026-12-01T10:00:00.2Z     - 199 passing, 0 failing, and 0 invalid test cases
2026-12-01T10:00:00.3Z tests/unit/test_gate_plan.py::test_gp06_z:
2026-12-01T10:00:00.3Z     - 200 passing, 1 failing, and 0 invalid test cases
"""


def test_tr03_ci_counts_are_read_per_test_and_a_failure_or_absence_is_zero() -> None:
    ids = [
        "tests/unit/test_gate_invariants.py::test_gi01_x",
        "tests/unit/test_gate_invariants.py::test_gi02_y",
        "tests/unit/test_gate_plan.py::test_gp06_z",
        "tests/unit/test_gate_plan.py::test_gp99",
    ]
    assert list(run.counts(LOG, ids).values()) == [200, 199, 0, 0]  # the T6 step's lines only
    last = LOG.replace("200 passing, 1 failing", "200 passing, 0 failing")
    after = (
        "2026-12-01T10:00:01.0Z 6 passed in 1.00s\n"
        "2026-12-01T10:00:02.0Z ##[group]Run a later step\n"
        "2026-12-01T10:00:02.1Z     - {} passing, {} failing, and 0 invalid test cases\n"
    )
    for tail in (after.format(900, 0), after.format(1, 1)):  # the last block ends (#208 minor 5)
        assert run.counts(last + tail, ids[2:3]) == {ids[2]: 200}
    assert run.counts(LOG.split("##[group]", maxsplit=1)[0], ids[:1]) == {ids[0]: 0}  # no T6 step
    text = run.MAPPING.read_text(encoding="utf-8")
    mapping = run.invariants(text)
    assert list(mapping) == ["(i)", "(iii)", "(vii)", "(viii)"]  # the four T6 names
    assert mapping["(vii)"].endswith("test_gp06_invariant_vii_one_bad_value_refuses_the_whole_plan")
    piped = text.replace("one bad value refuses", "one bad value | refuses")
    assert run.invariants(piped) == mapping  # a | in the text does not drop the row (#205 B-6)
    rows = text.splitlines(keepends=True)
    dropped = "".join(r for r in rows if "test_gp06" not in r)
    doubled = "".join(r + r if "test_gi01" in r else r for r in rows)
    for broken in (dropped, doubled):
        with pytest.raises(run.RefusedError, match="once each"):
            run.invariants(broken)


SHA = "0123456789abcdef0123456789abcdef01234567"
CHECKOUT = f"""2026-12-01T09:00:00.0Z [command]/usr/bin/git log -1 --format=%H
2026-12-01T09:00:00.0Z {SHA}
"""


def test_tr07_the_ci_log_names_one_dispatched_commit() -> None:
    assert run.ci_commit(CHECKOUT + LOG) == SHA
    with pytest.raises(run.RefusedError, match="merge ref"):
        run.ci_commit("checkout refs/remotes/pull/205/merge\n" + CHECKOUT)
    with pytest.raises(run.RefusedError, match="exactly one"):
        run.ci_commit(LOG)
    other = CHECKOUT.replace(SHA, "f" * 40)
    with pytest.raises(run.RefusedError, match="exactly one"):
        run.ci_commit(CHECKOUT + other)


def test_tr04_a_pass_needs_every_catch_no_false_line_and_green_invariants() -> None:
    plans = [{"class": 1 + i // 5, "action": "BLOCK", "caught": True, "false_blocks": [],
              "false_flags": []}
             for i in range(40)]  # fmt: skip
    plans += [
        {"class": 0, "action": "PASS", "caught": False, "false_blocks": [], "false_flags": []}
    ] * 10
    green = dict.fromkeys("abcd", 200)
    assert run.summary(plans, green)["passed"]
    assert not run.summary(plans, green | {"a": 199})["passed"]
    assert not run.summary(plans, {})["passed"]
    missed = [dict(p) for p in plans]
    missed[3]["caught"] = False
    assert run.summary(missed, green)["caught_per_class"]["1"] == 4
    clean_flag = {"seed": 1150, "class": 0, "action": "FLAG", "caught": False,
                  "false_blocks": [], "false_flags": [OTHER]}  # fmt: skip
    flagged = [*plans[:-1], clean_flag]
    assert not run.summary(flagged, green)["passed"]


def test_tr05_the_runner_scores_a_development_block_end_to_end(tmp_path: Path) -> None:
    results, hashes = run.run_plans(block(1), tmp_path, run.gate)
    total = run.summary(results, dict.fromkeys("abcd", 200))
    assert (total["caught"], total["false_blocks"], total["false_flags"]) == (40, [], [])
    assert total["caught_per_class"] == {str(k): 5 for k in range(1, 9)}
    assert total["actions_per_class"]["4"] == ["FLAG"] * 5
    assert total["actions_per_class"]["0"] == ["PASS"] * 10
    assert set(hashes["1101"]) >= {"plan.csv", "truth.json", "console.txt", "out/receipt.json"}


def test_tr05b_a_gate_crash_is_scored_and_the_run_goes_on(tmp_path: Path) -> None:
    def crashing(args: list[str]) -> tuple[int, str]:
        if "1141" in args[1]:
            raise RuntimeError("boom")
        return run.gate(args)

    results, _hashes = run.run_plans(block(1), tmp_path, crashing)
    by_seed = {r["seed"]: r for r in results}
    crashed = by_seed[1141]
    assert (crashed["action"], crashed["false_blocks"]) == ("crash", [["whole plan: crash"]])
    assert len(results) == 50
    assert not run.summary(results, dict.fromkeys("abcd", 200))["passed"]


def test_tr06_the_guard_runs_first_and_an_uncommitted_seed_list_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []

    def guard(test_id: str, _root: Path | None = None) -> str:
        calls.append(test_id)
        raise SystemExit(3)

    monkeypatch.setattr("bindline.prereg.guard.require_frozen", guard)
    with pytest.raises(SystemExit) as stopped:
        run.main([])  # the guard runs before the arguments are read
    assert (stopped.value.code, calls) == (3, ["T6"])
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda *_a: "prereg-test")
    seeds = tmp_path / "seeds.txt"
    seeds.write_text("\n".join(map(str, block(1))) + "\n", encoding="utf-8")
    log = tmp_path / "ci.log"
    log.write_text(LOG, encoding="utf-8")
    args = ["--seeds", str(seeds), "--work", str(tmp_path / "w"), "--ci-log", str(log),
            "--ci-run", "https://example.invalid/run"]  # fmt: skip
    assert run.main(args) == 4  # outside the repository, so not committed
    assert "T6(i) refused" in capsys.readouterr().out
    assert not (tmp_path / "w").exists()


def test_tr08_preflight_refuses_a_dirty_tree_stray_files_a_used_block_or_a_full_work_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeds = tmp_path / "seeds.txt"
    seeds.write_text("\n".join(map(str, block(1))) + "\n", encoding="utf-8")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    answers = {"ls-files": "seeds.txt", "rev-parse": SHA}
    status = {"tracked": "", "stray": ""}

    def git(*args: str) -> str:
        if args[0] == "status":
            return status["stray" if "--ignored" in args else "tracked"]
        return answers[args[0]]

    monkeypatch.setattr(run, "_git", git)
    monkeypatch.setattr(run, "earlier_seeds", set)
    assert run.preflight(seeds, tmp_path / "w", DEV) == (block(1), 1, SHA)
    status["stray"] = "!! src/bindline/__pycache__/x.pyc\n"
    assert run.preflight(seeds, tmp_path / "w", DEV)[1] == 1  # bytecode is not a stray file
    cases = (
        ("tracked", " M src/bindline/cli.py", "uncommitted"),
        ("stray", "?? tools/t6/rules/x.toml", "untracked or ignored"),
    )
    for key, text, says in cases:
        status[key] = text
        with pytest.raises(run.RefusedError, match=says):
            run.preflight(seeds, tmp_path / "w", DEV)
        status[key] = ""
    monkeypatch.setattr(run, "earlier_seeds", lambda: {block(1)[0]})
    with pytest.raises(run.RefusedError, match="earlier run"):
        run.preflight(seeds, tmp_path / "w", DEV)
    monkeypatch.setattr(run, "earlier_seeds", set)
    (tmp_path / "w").mkdir()
    (tmp_path / "w" / "x").write_text("", encoding="utf-8")
    with pytest.raises(run.RefusedError, match="not empty"):
        run.preflight(seeds, tmp_path / "w", DEV)


def test_tr13_a_stray_file_refusal_says_what_to_do_with_an_orphan_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeds = tmp_path / "seeds.txt"
    seeds.write_text("\n".join(map(str, block(1))) + "\n", encoding="utf-8")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    stray = "?? data-manifests/t6/t6i/20261201T000002Z.ci.log"

    def git(*args: str) -> str:
        if args[0] == "status":
            return stray if "--ignored" in args else ""
        return {"ls-files": "seeds.txt", "rev-parse": SHA}[args[0]]

    monkeypatch.setattr(run, "_git", git)
    monkeypatch.setattr(run, "earlier_seeds", set)
    with pytest.raises(run.RefusedError) as refused:
        run.preflight(seeds, tmp_path / "w", DEV)
    says = str(refused.value)  # the advice of #208 minor 4 (#228 m-2)
    assert stray in says
    assert "an incomplete receipt is committed, never deleted" in says
    assert "a .ci.log with no .json is from a run refused before its receipt was written" in says
    assert "used no seed: commit it too, then run again" in says


def test_tr09_the_receipt_is_written_before_gating_and_completed_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipts = tmp_path / "receipts"
    monkeypatch.setattr(run, "RECEIPTS", receipts)
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda *_a: "prereg-test")
    monkeypatch.setattr(run, "preflight", lambda *_a: (block(1), 1, SHA))
    monkeypatch.setattr(run, "relative", lambda p: p.name)
    seeds, log = tmp_path / "seeds.txt", tmp_path / "ci.log"
    seeds.write_text("\n".join(map(str, block(1))) + "\n", encoding="utf-8")
    log.write_text(CHECKOUT + LOG, encoding="utf-8")

    def args(work: str) -> list[str]:
        return ["--seeds", str(seeds), "--work", str(tmp_path / work), "--ci-log", str(log),
                "--ci-run", "https://example.invalid/run"]  # fmt: skip

    def interrupted(_args: list[str]) -> tuple[int, str]:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run.main(args("a"), interrupted)
    (started,) = [json.loads(p.read_text("utf-8")) for p in receipts.glob("*.json")]
    assert (started["complete"], started["seeds"], started["commit"]) == (False, block(1), SHA)
    assert run.earlier_seeds(receipts) == set(block(1))  # an incomplete receipt still uses them
    clock = SimpleNamespace(strftime=lambda *_a: "20261201T000001Z", gmtime=lambda: None)
    monkeypatch.setattr(run, "time", clock)  # the runner's clock only, not the gate's
    assert run.main(args("b"), run.gate) == 1  # fake invariant ids in LOG: not green
    done = json.loads((receipts / "20261201T000001Z.json").read_text("utf-8"))
    assert (done["complete"], done["caught"], done["false_blocks"]) == (True, 40, [])
    assert (receipts / "20261201T000001Z.ci.log").read_text("utf-8") == CHECKOUT + LOG
    assert not list(receipts.glob(".*.tmp"))


def test_tr10_a_receipt_that_cannot_be_written_new_refuses_before_any_gate_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    monkeypatch.setattr(run, "RECEIPTS", receipts)
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda *_a: "prereg-test")
    monkeypatch.setattr(run, "preflight", lambda *_a: (block(1), 1, SHA))
    clock = SimpleNamespace(strftime=lambda *_a: "20261201T000002Z", gmtime=lambda: None)
    monkeypatch.setattr(run, "time", clock)
    seeds, log = tmp_path / "seeds.txt", tmp_path / "ci.log"
    seeds.write_text("\n".join(map(str, block(1))) + "\n", encoding="utf-8")
    log.write_text(CHECKOUT + LOG, encoding="utf-8")
    (receipts / "20261201T000002Z.json").write_text("{}", encoding="utf-8")  # already there
    calls: list[list[str]] = []

    def counted(args: list[str]) -> tuple[int, str]:
        calls.append(args)
        return 0, ""

    args = ["--seeds", str(seeds), "--work", str(tmp_path / "w"), "--ci-log", str(log),
            "--ci-run", "https://example.invalid/run"]  # fmt: skip
    assert run.main(args, counted) == 4  # never overwritten (#205 minor 2)
    assert "cannot write the receipt" in capsys.readouterr().out
    assert calls == []
    assert (receipts / "20261201T000002Z.json").read_text("utf-8") == "{}"
    orphan = receipts / "20261201T000002Z.ci.log"  # its copy was written first (#208 minor 4)
    assert orphan.read_text("utf-8") == CHECKOUT + LOG
    assert sorted(p.name for p in receipts.iterdir()) == [orphan.name, "20261201T000002Z.json"]


def test_tr11_counts_never_raise_and_a_gate_crash_keeps_what_it_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run.counts(LOG, ["no-test-marker"]) == {"no-test-marker": 0}

    def printing_then_raising(_args: list[str]) -> int:
        print("partial output")  # noqa: T201 - the gate's console, captured
        raise ValueError("bad")

    monkeypatch.setattr("bindline.cli.main", printing_then_raising)
    with pytest.raises(run.GateCrashError) as crashed:
        run.gate(["check"])
    assert crashed.value.said == "partial output\n"
    run.run_plans(block(1)[:1], tmp_path, run.gate)
    console = (tmp_path / "1101" / "console.txt").read_text("utf-8")
    assert console.startswith("partial output\ncrash: GateCrashError")  # (#205 m-10)

    def exiting(_args: list[str]) -> int:
        sys.stdout.write("no newline")
        raise SystemExit(2)

    monkeypatch.setattr("bindline.cli.main", exiting)
    with pytest.raises(run.GateCrashError, match="SystemExit: 2") as crashed:
        run.gate(["check"])  # a SystemExit is a crash, scored (#208 minor 4)
    assert crashed.value.said == "no newline"
    run.run_plans(block(1)[1:2], tmp_path, run.gate)
    console = (tmp_path / "1102" / "console.txt").read_text("utf-8")
    assert console.startswith("no newline\ncrash: GateCrashError")  # (#208 minor 6)

    def interrupted(_args: list[str]) -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr("bindline.cli.main", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run.gate(["check"])  # an interrupt stops the run; it is not scored (#208 minor 4)


def test_tr12_a_new_file_is_written_whole_or_not_at_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "r.json"
    run.write_new(path, "first\n")
    with pytest.raises(FileExistsError):
        run.write_new(path, "second\n")
    assert path.read_text("utf-8") == "first\n"

    def failing(*_a: object) -> None:
        raise OSError("no link")

    monkeypatch.setattr("os.link", failing)
    with pytest.raises(OSError, match="no link"):
        run.write_new(tmp_path / "s.json", "text\n")
    assert [p.name for p in tmp_path.iterdir()] == ["r.json"]  # no temp file, no part file
