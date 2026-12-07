"""Tests for tools/t2/capture.py, IDs CA-01..CA-07 (docs/t2/hosted-cli-design.md, the capture,
Y A-80). A fake `claude` stands in for the CLI and writes the transcript a persisting call would;
no model is called."""

import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from tools.t2 import capture, probe, transcript

SESSION = "0f1e2d3c-4b5a-4968-8776-655443322110"
FAKE = """#!{python}
import glob, json, os, re, sys
cfg = json.load(open({cfg!r}))
args = sys.argv
if args[1:] == ["--version"]:
    sys.exit(print("2.1.323 (Claude Code)"))
sys.stdin.read()
newest = max(glob.glob(os.path.join(cfg["out"], "capture-*.json")), key=os.path.getmtime)
with open(os.path.join(cfg["out"], "seen.txt"), "a") as f:  # the receipt as the launch found it
    f.write(str(json.load(open(newest))["calls"][-1]["exit_code"]) + "\\n")
model = args[args.index("--model") + 1]
session = cfg.get("session", {session!r})
projects = os.path.join(os.environ["HOME"], ".claude", "projects")
if cfg.get("late_stray") and "--no-session-persistence" in args:  # after C-1: recorded only
    os.makedirs(projects, exist_ok=True)
    open(os.path.join(projects, "late.jsonl"), "a").close()
if "--no-session-persistence" not in args and cfg.get("transcript") is not None:
    folder = os.path.join(projects, re.sub(r"[^a-zA-Z0-9]", "-", os.getcwd()))
    os.makedirs(folder, exist_ok=True)
    fill = {{"@HOME@": os.environ["HOME"], "@CWD@": os.getcwd(), "@DIR@": os.path.basename(folder),
            "@USER@": os.environ.get("USER", ""), "@SESSION@": session}}
    text = "".join(json.dumps(e) + "\\n" for e in cfg["transcript"])
    for key, value in fill.items():
        text = text.replace(key, value)
    for name in [session + ".jsonl"] + cfg.get("extra", []):
        with open(os.path.join(folder, name), "w") as f:
            f.write(text)
    if cfg.get("stray"):
        os.makedirs(os.path.join(projects, "other"), exist_ok=True)
        open(os.path.join(projects, "other", "x.jsonl"), "w").close()
template = len(args[args.index("--system-prompt") + 1]) > 9
size = (1553 if template else 597) + cfg.get("drift", 0)
if template and "--no-session-persistence" in args:
    size += cfg.get("drift_control", 0)
none = cfg.get("no_model")
print(json.dumps({{"type": "system", "subtype": "init", "model": model,
                  "session_id": session,
                  "apiKeySource": cfg.get("source", "none")}}))
if not none:
    text = [{{"type": "text", "text": "READY"}}]
    print(json.dumps({{"type": "stream_event", "event": {{"type": "message_start"}}}}))
    print(json.dumps({{"type": "assistant", "message": {{"model": model, "content": text}}}}))
result = {{"type": "result", "subtype": "error" if none else "success", "is_error": bool(none),
          "result": "READY", "duration_api_ms": 0 if none else 9,
          "modelUsage": {{}} if none else {{model: {{}}}}}}
if not none and not cfg.get("no_usage"):
    result["usage"] = {{"input_tokens": size}}
print(json.dumps(result))
"""
ENTRIES = [{"type": "user", "message": {"content": "READY"}},
           {"type": "attachment", "attachment": {"type": "date", "date": "2026-11-13"},
            "rendered": [{"content": "Today's date is 2026-11-13."}], "renderedRole": "system"},
           {"type": "attachment", "attachment": {"type": "session_context",
                                                 "context": {"userEmail": "me@example.invalid"}}},
           {"type": "attachment", "attachment": {"type": "skill_listing", "content": "c"},
            "rendered": [{"content": "@HOME@ @CWD@ @DIR@ @USER@ @SESSION@"}]},
           {"type": "attachment", "attachment": {"type": "credential_org",
                                                 "organizationUuid": SESSION}},
           {"type": "assistant", "message": {"content": "READY"}}]  # fmt: skip


def fake(tmp: Path, **cfg: Any) -> str:
    config = tmp / "cfg.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    path = tmp / "claude"
    path.write_text(FAKE.format(python=sys.executable, cfg=str(config), session=SESSION))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Outside any session, with HOME, the receipts and a probe receipt in tmp_path."""
    for name in probe.in_session(os.environ):
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USER", "someuser")
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "OUT", tmp_path / "data-manifests" / "t2" / "cli")
    probe.OUT.mkdir(parents=True)
    ready = {"probe": "haiku-template-ready", "tier": probe.TIERS[0], "exit_code": 0,
             "message_models": [probe.TIERS[0]], "result": {"subtype": "success",
             "is_error": False, "usage": {"input_tokens": 2,
             "cache_creation_input_tokens": 353, "cache_read_input_tokens": 1198}}}  # fmt: skip
    (probe.OUT / "probe-1.json").write_text(json.dumps({"calls": [ready]}))
    return tmp_path


def run(home: Path, **cfg: Any) -> tuple[int, list[dict[str, Any]]]:
    code = capture.main(["--attest-extra-usage-off", "--auth-source", "none",
                         "--claude", fake(home, out=str(probe.OUT), **cfg)])  # fmt: skip
    bodies = [json.loads(p.read_text()) for p in sorted(probe.OUT.glob("capture-*.json"))]
    return code, bodies


def test_ca01_the_plan_keeps_four_launches_and_never_a_second_read() -> None:
    done = {"exit_code": 0, "message_models": [probe.TIERS[0]]}
    failed = {"exit_code": 1, "message_models": [], "result": {}}
    assert [c.name for c in capture.planned([])] == [c.name for c in capture.CAPTURES]
    first = [{"probe": "capture-read", **done}]
    assert [c.name for c in capture.planned(first)] == ["control-template-ready",
                                                        "sonnet-one-word-system",
                                                        "opus-one-word-system"]  # fmt: skip
    for unknown in ({"exit_code": "started"}, {"exit_code": None, "timed_out": True}):
        assert "capture-read" not in [
            c.name for c in capture.planned([{"probe": "capture-read", **unknown}])
        ]  # never repeated: it may have been read
    missed = [{"probe": "capture-read", **failed}]
    assert next(c.name for c in capture.planned(missed)) == "capture-read"  # a repeat, unread
    unlaunched = [{"probe": "capture-read", "exit_code": "not launched"}] * 4
    assert len(capture.planned(unlaunched)) == 4  # a guard stop before the launch uses none
    four = [{"probe": c.name, **failed} for c in capture.CAPTURES]
    assert len(capture.planned(four)) == 1  # the fifth launch only repeats one
    assert capture.planned([*four, {"probe": "x", **failed}]) == []
    assert capture.CAPTURES[0].persist
    assert not any(c.persist for c in capture.CAPTURES[1:])
    assert capture.CAPTURES[1] is capture.CONTROL  # C-1 again, persistence off, before C-2
    assert (capture.CONTROL.tier, capture.CONTROL.system) == (probe.TIERS[0], "template")
    assert "--no-session-persistence" not in probe.command(capture.CAPTURES[0])
    assert "--no-session-persistence" in probe.command(capture.CAPTURES[1])


def test_ca02_the_run_reads_redacts_removes_and_cross_checks(home: Path) -> None:
    code, (body,) = run(home, transcript=ENTRIES, session="named-session-9")  # not a UUID
    assert code == 0
    assert [c["probe"] for c in body["calls"]] == [c.name for c in capture.CAPTURES]
    read = body["calls"][0]["transcript"]
    assert (read["read"], read["removed"]) == (True, True)
    assert [e["kind"] for e in read["entries"]] == ["date", "session_context", "skill_listing",
                                                    "credential_org", "own entries"]  # fmt: skip
    assert re.fullmatch(r"(<private-\d> ){4}<private-\d>", read["entries"][2]["text"])
    assert (probe.OUT / "seen.txt").read_text().split() == ["started"] * 4  # written first
    assert read["entries"][0]["text"] == "Today's date is 2026-11-13."  # the rendered text
    every = json.dumps(body)
    for private in ("me@example.invalid", SESSION, str(home), "someuser", "t2-capture",
                    "named-session"):  # fmt: skip
        assert private not in every
    assert not list((home / ".claude" / "projects").iterdir())  # the folder is gone
    assert body["before"]["projects_files"] == body["after"]["projects_files"] == 0
    assert (body["control_check"]["ok"], body["control_check"]["capture_total"]) == (True, 1553)
    assert body["pinned"]["CLAUDE_CODE_TOTAL_TOKENS_REMINDER"] == "off"
    assert body["cross_check"] == {"capture_total": 1553, "probe_total": 1553, "within": 5,
                                   "ok": True}  # fmt: skip
    probes = probe.calls_so_far(probe.OUT)
    assert len(probes) == 1  # the probe's cap never counts a capture receipt
    for tokens, ok in ((1558, True), (1559, False)):
        gap = dict(body["calls"][0], result={"usage": {"input_tokens": tokens}})
        assert capture.cross_check(gap, probes)["ok"] is ok
    assert capture.cross_check({}, probes)["ok"] is None


def test_ca03_a_folder_present_before_the_call_stops_it_unlaunched(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made = home / "t2-capture-fixed"

    def fixed(**_: str) -> str:
        made.mkdir()
        return str(made)

    monkeypatch.setattr("tools.t2.capture.tempfile.mkdtemp", fixed)
    (home / ".claude" / "projects" / str(transcript.encode(str(made)))).mkdir(parents=True)
    code, (body,) = run(home, transcript=ENTRIES)
    assert code == 6
    assert body["calls"][0]["exit_code"] == "not launched"
    assert body["calls"][0]["guard"] == "the transcript folder existed before the call"
    assert not made.exists()


def test_ca04_no_model_removes_it_unread_and_a_guard_failure_touches_nothing(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, (body,) = run(home, transcript=ENTRIES, no_model=True)
    assert code == 6
    read = body["calls"][0]["transcript"]
    assert (read["read"], read["removed"], read["entries"]) == (False, True, None)
    assert not list((home / ".claude" / "projects").iterdir())
    for cfg in ({"extra": ["notes.jsonl"]}, {"session": ""}):  # another file; no session id
        for path in probe.OUT.glob("capture-*.json"):
            path.unlink()  # a fresh start for each guard case
        shutil.rmtree(home / ".claude" / "projects", ignore_errors=True)
        code, (body,) = run(home, transcript=ENTRIES, **cfg)
        read = body["calls"][0]["transcript"]
        assert (read["read"], read["removed"]) == (False, False)
        assert "session" in read["guard"]
        assert (code, len(body["calls"])) == (6, 1)  # the run stops at the guard
        assert body["stopped"].startswith("the transcript was not read")
        assert "left; remove it by hand" in capsys.readouterr().err


def test_ca05_refusals(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert capture.main(["--auth-source", "none"]) == 2  # no attestation
    bad = probe.OUT / "capture-0.json"
    bad.write_text("{not json")
    assert capture.main(["--attest-extra-usage-off", "--auth-source", "none",
                         "--claude", fake(home)]) == 5  # an unreadable receipt  # fmt: skip
    bad.unlink()
    good = probe.OUT / "probe-1.json"
    kept = good.read_text()
    other = json.dumps({"calls": [{"probe": "haiku-one-word-system", "exit_code": 0}]})
    failed = json.dumps({"calls": [{**json.loads(kept)["calls"][0], "exit_code": 1}]})
    for broken in ("{not json", json.dumps({"calls": []}), other, failed):  # no good template
        good.write_text(broken)
        assert run(home, transcript=ENTRIES) == (5, [])  # refused before any launch
    good.write_text(kept)
    code, (body,) = run(home, transcript=ENTRIES, source="key")
    assert (code, len(body["calls"]), body["stopped"]) == (6, 1, "auth source is 'key', not 'none'")
    run(home, transcript=ENTRIES)  # the read was done in run 1: only C-2 and C-3 are left
    code, bodies = run(home, transcript=ENTRIES)
    assert code == 5  # every capture done
    assert sum(len(b["calls"]) for b in bodies) == 4
    monkeypatch.setenv("CLAUDECODE", "1")
    assert capture.main(["--attest-extra-usage-off", "--auth-source", "none"]) == 4


def test_ca06_jeff_can_scrub_a_kind_before_commit(home: Path) -> None:
    assert capture.main(["--scrub", "date"]) == 5  # no receipt yet
    run(home, transcript=ENTRIES)
    for edge in ("capture-0.json", "capture-9.json"):  # the read sits between other receipts
        (probe.OUT / edge).write_text(json.dumps({"calls": []}))
    assert capture.main(["--scrub", "dtae"]) == 5  # a kind no entry has
    assert capture.main(["--scrub", "date"]) == 0
    (body,) = [
        b for p in probe.OUT.glob("capture-*.json") if (b := json.loads(p.read_text()))["calls"]
    ]
    entries = body["calls"][0]["transcript"]["entries"]
    assert entries[0] == {"kind": "date", "length": entries[0]["length"], "role": "system",
                          "rendered_length": 27, "scrubbed_by_jeff": True}  # fmt: skip
    assert "text" in entries[1]


def test_ca07_a_hashed_folder_name_stops_c1_unlaunched(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def hashed(_projects: Path, _cwd: Path) -> list[Path]:
        raise transcript.GuardError("the working directory's folder name would be hashed")

    monkeypatch.setattr("tools.t2.transcript.candidates", hashed)
    code, (body,) = run(home, transcript=ENTRIES)
    assert (code, body["calls"][0]["exit_code"]) == (6, "not launched")


def test_ca08_checks_stop_the_run_and_an_interrupt_leaves_no_transcript(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    projects = home / ".claude" / "projects"

    real_read = transcript.read

    def unreadable(error: BaseException) -> Any:
        def read(*_: object) -> None:
            raise error

        return read

    for cfg, why in (({"drift": 6}, "not within 5 tokens"), ({"no_usage": True}, "missing"),
                     ({"stray": True}, "changed during C-1"),
                     ({"unreadable": RecursionError()}, "RecursionError"),
                     ({"unreadable": UnicodeDecodeError("utf-8", b"", 0, 1, "x")},
                      "UnicodeDecodeError")):  # fmt: skip
        if isinstance(error := cfg.pop("unreadable", None), BaseException):
            monkeypatch.setattr(transcript, "read", unreadable(error))
        for path in probe.OUT.glob("capture-*.json"):
            path.unlink()
        shutil.rmtree(projects, ignore_errors=True)
        code, (body,) = run(home, transcript=ENTRIES, **cfg)
        assert (code, len(body["calls"]), why in body["stopped"]) == (6, 1, True)  # at C-1
    assert not list((projects).glob("-*"))  # a read that failed still removed the folder
    for path in probe.OUT.glob("capture-*.json"):
        path.unlink()
    shutil.rmtree(projects)
    monkeypatch.setattr(transcript, "read", real_read)  # a stray file after C-1: recorded only
    code, (body,) = run(home, transcript=ENTRIES, late_stray=True)
    assert (code, body["stopped"], body["after"]["projects_files"]) == (0, None, 1)
    for path in probe.OUT.glob("capture-*.json"):
        path.unlink()
    shutil.rmtree(projects)

    def interrupted(*_: object, cwd: Path, raw: list[str]) -> Any:
        folder = transcript.candidates(projects, cwd)[0]
        folder.mkdir(parents=True)
        (folder / f"{SESSION}.jsonl").write_text("{}")
        if named:  # an init event seen before the interrupt names the transcript
            raw.append(json.dumps({"type": "system", "subtype": "init", "session_id": SESSION}))
        raise KeyboardInterrupt

    monkeypatch.setattr(probe, "call", interrupted)
    real_rmtree = shutil.rmtree

    def failing(path: Path, **_: object) -> None:
        raise OSError(path)

    for named, removal in ((True, real_rmtree), (False, real_rmtree), (True, failing)):
        real_rmtree(projects, ignore_errors=True)
        monkeypatch.setattr("tools.t2.capture.shutil.rmtree", removal)
        with pytest.raises(KeyboardInterrupt):
            run(home, transcript=ENTRIES)
        removed = removal is real_rmtree and named
        assert bool(list(projects.iterdir())) is not removed  # removed unread, or reported
        (receipt,) = list(probe.OUT.glob("capture-*.json"))
        assert json.loads(receipt.read_text())["calls"][0]["exit_code"] == "started"  # counted
        receipt.unlink()
    assert "left; remove it by hand" in capsys.readouterr().err
    monkeypatch.setattr(probe, "new_receipt", lambda *_: (_ for _ in ()).throw(OSError()))
    assert capture.main(["--attest-extra-usage-off", "--auth-source", "none"]) == 5


def test_ca09_a_control_off_the_probe_stops_the_run_before_c2(home: Path) -> None:
    code, (body,) = run(home, transcript=ENTRIES, drift_control=6)
    assert [c["probe"] for c in body["calls"]] == ["capture-read", "control-template-ready"]
    assert (code, body["cross_check"]["ok"], body["control_check"]["ok"]) == (6, True, False)
    assert body["stopped"].startswith("control-template-ready's input total")
    assert run(home, transcript=ENTRIES)[0] == 5  # no C-2 or C-3 after a failed control
    started = {"calls": [{"probe": "control-template-ready", "exit_code": "started"}]}
    for path in probe.OUT.glob("capture-*.json"):
        path.write_text(json.dumps(started))  # a control of unknown outcome, never checked
    assert run(home, transcript=ENTRIES)[0] == 5


def test_ca10_the_control_alone_still_needs_the_probe_total(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    c1 = {"probe": "capture-read", "exit_code": 0, "message_models": [probe.TIERS[0]]}
    (probe.OUT / "capture-0.json").write_text(json.dumps({"calls": [c1]}))
    (probe.OUT / "probe-1.json").write_text(json.dumps({"calls": []}))
    assert run(home, transcript=ENTRIES)[0] == 5
    assert "C-1 or the control" in capsys.readouterr().err


def test_ca11_only_a_control_that_passed_and_succeeded_opens_c2_and_c3(home: Path) -> None:
    c1 = {"probe": "capture-read", "exit_code": 0, "message_models": [probe.TIERS[0]]}
    control = {"probe": "control-template-ready", "tier": probe.TIERS[0], "exit_code": 0,
               "message_models": [probe.TIERS[0]], "init": {"apiKeySource": "none"},
               "result": {"subtype": "success", "is_error": False}}  # fmt: skip
    bodies: list[dict[str, Any]] = []
    for source, code in (("key", 5), ("none", 0)):  # a control on the wrong auth is no pass
        for path in probe.OUT.glob("capture-*.json"):
            path.unlink()
        earlier = {"auth_source_expected": "none", "control_check": {"ok": True},
                   "calls": [c1, {**control, "init": {"apiKeySource": source}}]}  # fmt: skip
        (probe.OUT / "capture-0.json").write_text(json.dumps(earlier))
        result, bodies = run(home, transcript=ENTRIES)
        assert result == code
    assert [c["probe"] for c in bodies[-1]["calls"]] == ["sonnet-one-word-system",
                                                         "opus-one-word-system"]  # fmt: skip
    (probe.OUT / "capture-0.json").write_text(json.dumps({"control_check": None, "calls": []}))
    assert capture.control_passed(probe.OUT) is False  # a hand-edited null refuses cleanly
