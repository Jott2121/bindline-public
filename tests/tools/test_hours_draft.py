"""Tests for tools/hours_draft.py (HD-01..HD-13). Transcripts are synthetic; no session is read."""

import csv
import io
import json
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from tools import hours_draft

DAY = "2026-11-15"


def tool(ts: str, name: str = "Bash", call: str | None = None, **given: Any) -> str:
    block = {"type": "tool_use", "name": name, "input": given, **({"id": call} if call else {})}
    return json.dumps({"timestamp": ts, "type": "assistant", "message": {"content": [block]}})


def result(ts: str, text: str = "ok", call: str | None = None) -> str:
    block = {"type": "tool_result", "content": [{"type": "text", "text": text}],
             **({"tool_use_id": call} if call else {})}  # fmt: skip
    return json.dumps({"timestamp": ts, "type": "user", "message": {"content": [block]}})


def agent(ts: str, call: str, job: str, **given: Any) -> list[str]:
    """An agent launched in the background (the default), and its launch result."""
    launched = f"Async agent launched successfully.\nagentId: {job} (internal)"
    return [tool(ts, "Agent", call=call, **given), result(ts, launched, call=call)]


def notice(ts: str, task: str, status: str = "completed") -> str:
    text = f"<task-notification><task-id>{task}</task-id><status>{status}</status>"
    return json.dumps({"timestamp": ts, "type": "user", "message": {"content": text},
                       "origin": {"kind": "task-notification"}})  # fmt: skip


def user(ts: str, text: object, **flags: bool) -> str:
    return json.dumps({"timestamp": ts, "type": "user", "message": {"content": text}, **flags})


def queued(ts: str, prompt: str, **origin: str) -> str:
    """A queued command: a notice, an agent's reply or Jeff's message, by its origin."""
    body = {"type": "queued_command", "prompt": prompt, "origin": origin}
    return json.dumps({"timestamp": ts, "type": "attachment", "attachment": body})


def draft(lines: list[str], day: str = DAY, wait: int = hours_draft.WAIT) -> list[dict[str, str]]:
    log = hours_draft.events(lines)
    found = hours_draft.blocks(log.actions, 8, wait) + hours_draft.runs(log.jobs, log.ends)
    return hours_draft.rows(date.fromisoformat(day), 5, found, log.approvals)


def notes(lines: list[str], day: str = DAY, wait: int = hours_draft.WAIT) -> list[str]:
    return [r["note"] for r in draft(lines, day, wait)]


def windows(lines: list[str], day: str = DAY, wait: int = hours_draft.WAIT) -> list[str]:
    return [r["note"].split("(")[1].removesuffix(" UTC)") for r in draft(lines, day, wait)]


def table(lines: list[str]) -> list[tuple[str, str, str]]:
    return [(r["who"], r["charged"], r["note"].split("(")[1][:11]) for r in draft(lines)]


def test_hd01_an_idle_gap_splits_blocks_only_beyond_the_gap() -> None:
    lines = [tool("2026-11-15T10:00:00Z", "merge_pull_request", pullNumber=12),
             tool("2026-11-15T10:08:00Z"), tool("2026-11-15T10:16:01Z")]  # fmt: skip
    assert notes(lines) == ["#12: TODO (10:00-10:08 UTC)", "no PR: TODO (10:16-10:17 UTC)"]


def test_hd02_the_leads_own_calls_hold_a_gap_only_when_their_result_comes_back() -> None:
    lines = [tool("2026-11-15T10:00:00Z", call="t1"), result("2026-11-15T10:09:30Z", call="t1"),
             tool("2026-11-15T10:10:00Z"),
             tool("2026-11-15T11:00:00Z", "AskUserQuestion", call="q1"),  # Jeff's time
             result("2026-11-15T11:50:00Z", call="q1"),
             tool("2026-11-15T12:00:00Z", "ExitPlanMode", call="q2"),
             result("2026-11-15T12:30:00Z", call="q2"),
             tool("2026-11-15T13:00:00Z", call="t2"), result("2026-11-15T15:00:00Z", call="t2"),
             tool("2026-11-15T16:00:00Z", call="lost"), tool("2026-11-15T16:30:00Z"),
             tool("2026-11-15T17:00:00Z", call="t3"),
             result("2026-11-15T19:00:01Z", call="t3"),
             json.dumps({"timestamp": "2026-11-15T20:00:00Z", "type": "assistant",
                         "isSidechain": True, "message": {"content": []}})]  # fmt: skip
    assert windows(lines) == ["10:00-10:10", "11:00-11:01", "12:00-12:01",
                              "13:00-15:00",  # ended at 120 minutes: counted
                              "16:00-16:01", "16:30-16:31",  # a result never seen holds nothing
                              "17:00-17:01", "19:00-19:01"]  # fmt: skip


def test_hd03_a_background_agent_is_its_own_uncharged_run_and_holds_nothing() -> None:
    lines = [*agent("2026-11-15T10:00:00Z", "c1", "a1", model="fable"),
             queued("2026-11-15T10:30:00Z", "report", kind="peer", senderTaskId="a1"),
             notice("2026-11-15T10:31:00Z", "a1"), tool("2026-11-15T10:40:00Z"),
             tool("2026-11-15T11:00:00Z", "Agent", call="f", run_in_background=False),
             result("2026-11-15T11:20:00Z", "Done. agentId: x9 (internal)", call="f"),
             notice("2026-11-15T11:30:00Z", "x9"),
             tool("2026-11-15T12:00:00Z", "Read", call="r"),
             result("2026-11-15T12:00:10Z", "Async agent launched\nagentId: r1", call="r"),
             notice("2026-11-15T12:30:00Z", "r1"),
             *agent("2026-11-15T13:00:00Z", "c2", "e1"),
             notice("2026-11-15T13:40:00Z", "e1", "failed"),
             *agent("2026-11-15T14:00:00Z", "c3", "e1"),  # resumed: its old notice is past
             *agent("2026-11-15T15:00:00Z", "c4", "k"), *agent("2026-11-15T15:30:00Z", "c5", "k"),
             notice("2026-11-15T15:40:00Z", "k"),
             json.dumps({"timestamp": "2026-11-15T16:00:00Z", "type": "user",
                         "origin": {"kind": "peer", "from": "zz"},
                         "message": {"content": "Y A-77"}})]  # fmt: skip
    assert table(lines) == [("opus", "Y", "10:00-10:01"), ("fable", "N", "10:00-10:30"),
                            ("opus", "Y", "10:40-10:41"), ("opus", "Y", "11:00-11:20"),
                            ("opus", "Y", "12:00-12:01"), ("opus", "Y", "13:00-13:01"),
                            ("engineer", "N", "13:00-13:40"), ("opus", "Y", "14:00-14:01"),
                            ("opus", "Y", "15:00-15:01"), ("opus", "Y", "15:30-15:31"),
                            ("engineer", "N", "15:30-15:40")]  # fmt: skip


def test_hd04_a_call_holds_only_when_its_result_comes_within_wait_minutes() -> None:
    start = [tool("2026-11-15T15:00:00Z", call="w"), tool("2026-11-15T16:00:00Z")]
    assert windows([*start, result("2026-11-15T17:00:00Z", call="w")]) == ["15:00-17:00"]
    assert windows([*start, result("2026-11-15T17:00:01Z", call="w")]) == [
        "15:00-15:01",
        "16:00-16:01",
        "17:00-17:01",
    ]
    short = [tool("2026-11-15T15:00:00Z", call="w"), tool("2026-11-15T15:15:00Z")]
    assert windows([*short, result("2026-11-15T15:20:00Z", call="w")], wait=20) == ["15:00-15:20"]
    assert windows([*short, result("2026-11-15T15:20:01Z", call="w")], wait=20) == [
        "15:00-15:01",
        "15:15-15:20",
    ]
    flipped = [
        tool("2026-11-15T18:30:00Z"),
        result("2026-11-15T18:00:00Z", call="z"),
        tool("2026-11-15T18:00:00Z", call="z"),
    ]  # a result sorted before its call
    assert windows(flipped) == ["18:00-18:01", "18:30-18:31"]


def test_hd05_approval_lines_only_and_only_ids_outside_parentheticals() -> None:
    many = " ".join(f"Y A-{100001 + n}" for n in range(15))
    out = draft([user("2026-11-15T17:43:20Z", "Y A-89"),
                 user("2026-11-14T23:59:59Z", "Y A-88"), user("2026-11-15T00:00:00Z", "Y A-87"),
                 tool("2026-11-15T17:00:00Z"), user("2026-11-15T17:44:00Z", "ok go"),
                 user("2026-11-15T18:00:00Z", "Y A-90 (but not Y A-91 yet)"),
                 user("2026-11-15T18:01:00Z", "Y A-92 means yes"),
                 user("2026-11-15T18:02:00Z", [{"type": "text", "text": "Y A-93 Y A-94"}]),
                 user("2026-11-15T18:03:00Z", "Y A-96 (x) Y A-97 (a (nested Y A-98) b)"),
                 user("2026-11-15T18:04:00Z", "Y A-80\n(ok\nthen)"),
                 user("2026-11-15T18:05:00Z", "(Y A-99"),
                 user("2026-11-15T18:06:00Z", "Y A-1234567"),
                 user("2026-11-15T18:07:00Z", "Y A-\u0663"), user("2026-11-15T18:08:00Z", many),
                 user("2026-11-16T00:00:00Z", "Y A-95")])  # fmt: skip
    assert [(r["entry_id"], r["mode"], r["minutes"], r["note"]) for r in out[:7]] == [
        ("H-20261115-jeff-01", "jeff-approval", "1", '"Y A-87": TODO (00:00 UTC)'),
        ("H-20261115-opus-01", "bot-attended", "1", "no PR: TODO (17:00-17:01 UTC)"),
        ("H-20261115-jeff-02", "jeff-approval", "1", '"Y A-89": TODO (17:43 UTC)'),
        ("H-20261115-jeff-03", "jeff-approval", "1", '"Y A-90": TODO (18:00 UTC)'),
        ("H-20261115-jeff-04", "jeff-approval", "1", '"Y A-93 Y A-94": TODO (18:02 UTC)'),
        ("H-20261115-jeff-05", "jeff-approval", "1", '"Y A-96 Y A-97": TODO (18:03 UTC)'),
        ("H-20261115-jeff-06", "jeff-approval", "1", '"Y A-80": TODO (18:04 UTC)'),
    ]
    last, *rest = out[7:]
    assert rest == []
    assert len(last["note"]) <= 80
    assert last["note"].startswith('"Y A-100001 Y A-100002')
    assert last["note"].endswith(' +10": TODO (18:08 UTC)')


def test_hd06_midnight_cuts_and_the_days_edges() -> None:
    lines = [tool("2026-11-14T23:50:00Z"), tool("2026-11-14T23:57:00Z"),
             tool("2026-11-15T00:03:00Z"), tool("2026-11-15T00:06:30Z"),
             tool("2026-11-16T00:00:00Z")]  # fmt: skip
    assert windows(lines, "2026-11-14") == ["23:50-24:00"]
    first, *rest = draft(lines)
    assert (first["note"], first["minutes"]) == ("no PR: TODO (00:00-00:06 UTC)", "6")
    assert rest == []  # a block that starts at the next midnight is the next day's
    midnight = [tool("2026-11-15T00:00:00Z")]
    assert (windows(midnight, "2026-11-14"), windows(midnight)) == ([], ["00:00-00:01"])
    touching = [tool("2026-11-14T23:55:00Z"), tool("2026-11-15T00:00:00Z")]
    assert (windows(touching, "2026-11-14"), windows(touching)) == (["23:55-24:00"], [])
    crossing = [tool("2026-11-14T23:55:00Z"), tool("2026-11-15T00:00:30Z")]
    assert windows(crossing) == ["00:00-00:01"]


def test_hd07_a_block_over_600_minutes_is_split() -> None:
    lines = [tool(f"2026-11-15T{m // 60:02d}:{m % 60:02d}:00Z") for m in range(0, 720, 5)]
    exact = [*lines[:120], tool("2026-11-15T10:00:30Z")]
    assert [(r["minutes"], r["note"]) for r in draft(exact)] == [
        ("600", "no PR: TODO (00:00-10:00 UTC)")
    ]
    out = draft(lines)
    assert [(r["minutes"], r["note"]) for r in out] == [
        ("600", "no PR: TODO (00:00-10:00 UTC)"),
        ("115", "no PR: TODO (10:00-11:55 UTC)"),
    ]
    late = [tool(f"2026-11-15T{m // 60:02d}:{m % 60:02d}:00Z") for m in range(780, 1440, 5)]
    assert windows([*late, tool("2026-11-16T00:01:00Z")]) == ["13:00-23:00", "23:00-24:00"]


def test_hd08_notes_prs_odd_lines_and_naive_times(monkeypatch: pytest.MonkeyPatch) -> None:
    many = [tool(f"2026-11-15T08:{n:02d}:00Z", "x", pullNumber=1000 + n) for n in range(20)]
    long_note = notes(many)[0]
    assert len(long_note) <= 80
    assert long_note.startswith("#1000 #1001")
    assert " +" in long_note
    fits = [10000, 10001, 10002, 1003, 1004, 1005, 1006, 1007, 1008]
    full = [tool(f"2026-11-15T08:{n:02d}:00Z", "x", pullNumber=p) for n, p in enumerate(fits)]
    assert len(notes(full)[0]) == 80
    assert notes(full)[0].startswith("#10000 #10001 #10002 #1003")
    assert notes(full)[0].endswith("#1008: TODO (08:00-08:08 UTC)")
    huge = [tool("2026-11-15T08:00:00Z", "x", pullNumber=10**80)]
    assert notes(huge) == ["+1: TODO (08:00-08:01 UTC)"]
    odd = [tool("2026-11-15T09:00:00Z", "x", pullNumber=True),
           tool("2026-11-15T09:00:10Z", "x", issue_number=-3),
           tool("2026-11-15T09:00:20Z", "x", pullNumber="9"),
           tool("2026-11-15T09:00:30Z", "x", pullNumber=7),
           tool("2026-11-15T09:00:40Z", "x", issue_number=5),
           tool("2026-11-15T09:00:50Z", "x", pullNumber=7),
           tool("2026-11-15T09:01:00", "x")]  # fmt: skip
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        assert notes(list(reversed(odd))) == ["#7 #5: TODO (09:00-09:01 UTC)"]  # naive is UTC
    finally:
        monkeypatch.undo()
        time.tzset()
    deep = '{"timestamp": "2026-11-15T07:00:00Z", "type": "user", "message": {"content": '
    broken = [json.dumps({"timestamp": "0001-01-01T00:00:00+01:00", "type": "assistant"}),
              "[" * 100000, deep + '[{"content": ' * 2000 + '"x"' + "}]" * 2000 + "}}"]  # fmt: skip
    assert notes(broken) == []


def test_hd09_the_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    raw = tmp_path / "raw.jsonl"
    raw.write_bytes(b"\xff\xfe not text\n" + tool("2026-11-15T07:00:00Z").encode())
    assert hours_draft.main([str(raw), DAY, "--week", "5"]) == 0
    assert "07:00-07:01" in capsys.readouterr().out
    path = tmp_path / "t.jsonl"
    path.write_text(
        "\n".join(
            [
                "not json",
                "[1]",
                json.dumps({"timestamp": "bad"}),
                json.dumps({"type": "user"}),
                json.dumps({"timestamp": 5}),
                json.dumps({"timestamp": "2026-11-15T08:00:00Z", "type": "x"}),
                json.dumps(
                    {"timestamp": "2026-11-15T08:00:00Z", "type": "user", "message": {"content": 4}}
                ),
                tool("2026-11-15T08:00:00Z"),
                tool("2026-11-15T08:02:00Z"),
            ]
        )
    )
    assert hours_draft.main([str(path), DAY, "--week", "5", "--gap", "1"]) == 0
    got = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [(r["entry_id"], r["note"]) for r in got] == [
        ("H-20261115-opus-01", "no PR: TODO (08:00-08:01 UTC)"),
        ("H-20261115-opus-02", "no PR: TODO (08:02-08:03 UTC)"),
    ]
    assert list(got[0]) == hours_draft.COLUMNS
    assert (got[0]["item"], got[0]["step"], got[0]["charged"]) == ("M7", "W1-40", "Y")
    agents = tmp_path / "a.jsonl"
    agents.write_text("\n".join([*agent("2026-11-15T06:00:00Z", "c", "g1"),
                                 notice("2026-11-15T06:20:00Z", "g1"),
                                 tool("2026-11-15T06:30:00Z", call="w"),
                                 tool("2026-11-15T06:45:00Z"),
                                 result("2026-11-15T06:55:00Z", call="w"),
                                 tool("2026-11-15T07:04:00Z")]))  # fmt: skip
    assert hours_draft.main([str(agents), DAY, "--week", "5", "--wait", "20"]) == 0
    got = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [(r["who"], r["note"]) for r in got] == [
        ("opus", "no PR: TODO (06:00-06:01 UTC)"),
        ("engineer", "run: TODO (06:00-06:20 UTC)"),
        ("opus", "no PR: TODO (06:30-06:31 UTC)"),  # --wait 20: the 25-minute call holds none
        ("opus", "no PR: TODO (06:45-06:46 UTC)"),
        ("opus", "no PR: TODO (06:55-06:56 UTC)"),
        ("opus", "no PR: TODO (07:04-07:05 UTC)"),  # 9 minutes after: past the default gap
    ]
    assert (got[1]["mode"], got[1]["charged"]) == ("unattended-agent", "N")
    for edge in (["--gap", "60"], ["--wait", "480"], ["--gap", "1", "--wait", "1"]):
        assert hours_draft.main([str(path), DAY, "--week", "5", *edge]) == 0
    for bad in (["--gap", "0"], ["--gap", "61"], ["--wait", "0"], ["--wait", "481"]):
        with pytest.raises(SystemExit):
            hours_draft.main([str(path), DAY, "--week", "5", *bad])


def test_hd10_which_messages_end_a_run_and_which_results_start_one() -> None:
    for status in ("completed", "failed", "killed", "stopped", "cancelled", "error"):
        ended = [*agent("2026-11-15T10:00:00Z", "c", "Job_1"),
                 notice("2026-11-15T10:30:00Z", "Job_1", status)]  # fmt: skip
        assert table(ended)[-1] == ("engineer", "N", "10:00-10:30"), status
    running = [*agent("2026-11-15T10:00:00Z", "c", "j"),
               notice("2026-11-15T10:20:00Z", "j", "running"),
               queued("2026-11-15T10:40:00Z", "<task-notification><task-id>j</task-id>"
                      "<status>killed</status>", kind="task-notification")]  # fmt: skip
    assert table(running)[-1] == ("engineer", "N", "10:00-10:40")
    buried = [tool("2026-11-15T11:00:00Z", "Agent", call="f"),
              result("2026-11-15T11:00:10Z", "Report: Async agent launched\nagentId: q1", call="f"),
              notice("2026-11-15T11:40:00Z", "q1"),
              tool("2026-11-15T12:00:00Z", "Bash", call="b", run_in_background=True),
              result("2026-11-15T12:00:10Z", "running in background with ID: b1", call="b"),
              notice("2026-11-15T12:30:00Z", "b1"),
              *agent("2026-11-15T13:00:00Z", "c", "u1", run_in_background=True),
              queued("2026-11-15T13:10:00Z", "hi", kind="human", senderTaskId="u1"),
              json.dumps({"timestamp": "2026-11-15T13:20:00Z", "type": "user", "isMeta": True,
                          "origin": {"kind": "peer", "from": "u1"}, "message": {"content": "x"}}),
              queued("2026-11-15T13:30:00Z", "done", kind="peer", from_="")]  # fmt: skip
    assert table(buried) == [("opus", "Y", "11:00-11:01"), ("opus", "Y", "12:00-12:01"),
                             ("opus", "Y", "13:00-13:01")]  # fmt: skip
    odd = [tool("2026-11-15T12:00:00+02:00", "x", pullNumber=0),
           json.dumps({"timestamp": "2026-11-15T12:30:00Z", "type": "system"}),
           json.dumps({"timestamp": "2026-11-15T13:00:00Z", "type": "attachment",
                       "attachment": {"type": "other", "prompt": "Y A-7",
                                      "origin": {"kind": "human"}}}),
           json.dumps({"timestamp": "2026-11-15T13:10:00Z", "type": "attachment",
                       "attachment": {"type": "queued_command", "origin": "x"}})]  # fmt: skip
    assert notes(odd) == ["no PR: TODO (10:00-10:01 UTC)"]


def test_hd11_approvals_typed_or_queued_once_and_never_from_tools_peers_or_meta() -> None:
    out = draft(
        [
            queued("2026-11-15T09:00:00Z", "Y A-39", kind="human"),
            user("2026-11-15T09:05:00Z", "Y A-39"),  # the queued one delivered: one row
            queued("2026-11-15T09:01:00Z", "I agree", kind="human"),
            queued("2026-11-15T09:02:00Z", "Y A-40", kind="peer", senderTaskId="p"),
            result("2026-11-15T09:03:00Z", "Y A-41"),
            user("2026-11-15T09:04:00Z", "Y A-42", isMeta=True),
            user("2026-11-15T09:05:30Z", "Y A-43", isSidechain=True),
            user("2026-11-15T09:06:00Z", "Y A-1(x)2"),
            user("2026-11-15T09:07:00Z", "Y A-44"),
            user("2026-11-15T09:17:01Z", "Y A-44"),
        ]
    )
    jeff = [r["note"] for r in out if r["who"] == "jeff"]
    assert jeff == ['"Y A-39": TODO (09:00 UTC)', '"Y A-44": TODO (09:07 UTC)',
                    '"Y A-44": TODO (09:17 UTC)']  # fmt: skip
    bad = '{"timestamp": "2026-11-15T09:08:00Z", "type": "user", "n": ' + "9" * 5000 + "}"
    log = hours_draft.events([bad])
    assert (log.actions, log.approvals, log.jobs, log.ends) == ([], [], [], {})


def test_hd12_run_and_approval_edges() -> None:
    t = [datetime(2026, 11, 15, 10, m, tzinfo=UTC) for m in range(0, 60, 10)]
    assert hours_draft.runs([(t[3], "k", "fable"), (t[0], "k", "fable")], {"k": [t[4]]}) == [
        hours_draft.Block(t[3], t[4], who="fable")
    ]  # jobs sorted before relaunches are found
    assert hours_draft.runs([(t[0], "k", "x"), (t[3], "k", "x")], {"k": [t[3]]}) == []
    assert hours_draft.runs([(t[0], "k", "x")], {"k": [t[0]]}) == []  # no end after the start
    lines = [tool("2026-11-15T11:00:00Z", "Agent", call="b", run_in_background=True),
             result("2026-11-15T11:00:05Z", "Started. agentId: rb1", call="b"),
             json.dumps({"timestamp": "2026-11-15T11:30:00Z", "type": "user",
                         "origin": {"kind": "peer", "from": "rb1"}, "message": {"content": "x"}}),
             json.dumps({"timestamp": "2026-11-15T11:31:00Z", "type": "user",
                         "origin": {"kind": "task-notification"},
                         "message": {"content": "Y A-50"}}),
             json.dumps({"timestamp": "2026-11-15T11:32:00Z", "type": "system", "attachment":
                         {"type": "queued_command", "prompt": "Y A-51",
                          "origin": {"kind": "human"}}})]  # fmt: skip
    assert table(lines) == [("opus", "Y", "11:00-11:01"), ("engineer", "N", "11:00-11:30")]
    late, early = (t[1], ["A-1"]), (t[0], ["A-1"])
    out = hours_draft.rows(date(2026, 11, 15), 5, [], [late, early])
    assert [r["note"] for r in out] == ['"Y A-1": TODO (10:00 UTC)']  # 10 minutes apart: one
    log = hours_draft.events([tool("2026-11-15T12:00:00Z"), tool("2026-11-15T12:09:00Z")])
    assert len(hours_draft.blocks(log.actions)) == 2  # the default gap is 8 minutes


def test_hd13_concurrent_runs_parsing_and_cli_defaults(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    two = [*agent("2026-11-15T10:00:00Z", "c1", "x1", model="opus"),
           *agent("2026-11-15T10:05:00Z", "c2", "x2"),  # another agent launched mid-run
           notice("2026-11-15T10:20:00Z", "x2"),
           json.dumps({"timestamp": "2026-11-15T10:30:00Z", "type": "user",
                       "message": {"content": "<task-notification><task-id>x1</task-id>"
                                              "<status>completed</status>"}})]  # fmt: skip
    assert [row for row in table(two) if row[0] != "opus"] == [
        ("engineer", "N", "10:00-10:30"),
        ("engineer", "N", "10:05-10:20"),
    ]
    bash = [tool("2026-11-15T11:00:00Z", "Agent", call="b", run_in_background=True),
            result("2026-11-15T11:00:30Z", "Command running in background with ID: ab-1.",
                   call="b"),
            notice("2026-11-15T11:05:10Z", "ab-1")]  # fmt: skip
    assert table(bash)[-1] == ("engineer", "N", "11:00-11:05")
    assert draft(bash)[-1]["minutes"] == "5"  # the 11:00:30 start is floored to the minute
    nested = json.dumps({"timestamp": "2026-11-15T12:00:00Z", "type": "user", "message":
                         {"content": [{"type": "tool_result", "tool_use_id": "n",
                                       "content": [{"content": "agentId: nn1"}]}]}})  # fmt: skip
    started = [tool("2026-11-15T12:00:00Z", "Agent", call="n", run_in_background=True), nested,
               notice("2026-11-15T12:10:00Z", "nn1")]  # fmt: skip
    assert table(started)[-1] == ("engineer", "N", "12:00-12:10")
    days = [user("2026-11-14T23:58:00Z", "  Y A-60"), user("2026-11-15T00:03:00Z", "Y A-60")]
    assert notes(days, "2026-11-14") == ['"Y A-60": TODO (23:58 UTC)']
    assert notes(days) == []  # the repeat across midnight adds no row
    log = hours_draft.events([tool("2026-11-15T13:00:00Z"), tool("2026-11-15T13:08:00Z")])
    assert len(hours_draft.blocks(log.actions)) == 1  # 8 minutes apart: still one block
    path = tmp_path / "w.jsonl"
    path.write_text("\n".join([tool("2026-11-15T14:00:00Z", call="w"),
                               result("2026-11-15T14:25:00Z", call="w")]))  # fmt: skip
    assert hours_draft.main([str(path), DAY, "--week", "5"]) == 0  # the default wait is 120
    assert "14:00-14:25" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        hours_draft.main([str(path), DAY])  # --week is required
