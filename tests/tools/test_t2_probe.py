"""Tests for tools/t2/probe.py, IDs P-01..P-26 (docs/t2/hosted-cli-design.md, D-0; Y A-66).

A fake `claude` executable stands in for the CLI; no model is called. The fake's stream carries
the kinds of value the receipt must never keep: an e-mail, paths, plugin and MCP server names, a
session id, and an error text naming an account (Fable on #154, B-1).
"""

import fcntl
import json
import os
import signal
import stat
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from tools.t2 import probe, render

PERSONAL = ("someone@example.invalid", "/Users/someone", "my-private-server", "abc-session")

FAKE = """#!{python}
import json, os, sys, time
cfg = json.load(open({cfg!r}))
if sys.argv[1:] == ["--version"]:
    print("9.9.9 (Claude Code)")
    sys.exit(0)
if cfg.get("exit_now"):
    sys.exit(3)
if cfg.get("sleep"):
    time.sleep(30)
user = sys.stdin.read()
source = cfg.get("source", "none")
if cfg.get("switch_after") is not None:
    count = {cfg!r} + ".n"
    made = int(open(count).read()) if os.path.exists(count) else 0
    open(count, "w").write(str(made + 1))
    source = "other" if made >= cfg["switch_after"] else source
args = sys.argv
model = args[args.index("--model") + 1] + cfg.get("suffix", "")
effort = args[args.index("--effort") + 1]
flags = "--safe-mode" in args or "--setting-sources" in args
planted = os.path.exists("CLAUDE.md") and not flags
answer = "CANARY-7" if planted else ("READY" if "READY" in user else "21")
if cfg.get("error"):
    answer = "Account someone@example.invalid has hit its limit"
think = effort == "high" and cfg.get("think_high", True)
out = 40 if effort == "high" else 10
sys.stderr.write(cfg.get("stderr", ""))
events = [
    {{"type": "system", "subtype": "init", "model": model,
      "apiKeySource": source, "tools": [],
      "mcp_servers": [{{"name": "my-private-server", "status": "ok"}}],
      "plugins": [{{"name": "p", "path": "/Users/someone/.claude/plugins/p"}}],
      "slash_commands": [], "email": "someone@example.invalid", "cwd": "/Users/someone/x",
      "session_id": "abc-session", "thinking": {{"budget": "x" * 50}}}},
    {{"type": "stream_event", "event": {{"type": "message_start"}}}},
]
if think:
    events.append({{"type": "stream_event", "event": {{"type": "content_block_start",
                    "content_block": {{"type": "thinking"}}}}}})
events.append({{"type": "stream_event", "event": {{"type": "content_block_delta",
                "delta": {{"type": "text_delta"}}}}}})
blocks = ([{{"type": "thinking"}}] if think else []) + [{{"type": "text", "text": answer}}]
events.append({{"type": "assistant", "message": {{"model": model, "content": blocks,
                "usage": {{"input_tokens": len(user), "output_tokens": out}}}}}})
events.append({{"type": "result", "subtype": "error" if cfg.get("fail") else "success",
                "is_error": bool(cfg.get("fail")), "num_turns": 1, "result": answer,
                "usage": {{"input_tokens": len(user), "output_tokens": out}},
                "modelUsage": {{model: {{"inputTokens": len(user)}}}}}})
if cfg.get("no_model"):
    events = events[:1] + [{{"type": "result", "subtype": "error", "is_error": True}}]
for event in events:
    print(json.dumps(event), flush=True)
"""


def fake_claude(tmp: Path, **cfg: Any) -> str:
    config = tmp / "cfg.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    path = tmp / "claude"
    path.write_text(FAKE.format(python=sys.executable, cfg=str(config)), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def outside(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run main outside any Claude Code session, with HOME and the receipts in tmp_path."""
    for name in probe.in_session(os.environ):
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "OUT", tmp_path / "data-manifests" / "t2" / "cli")
    return tmp_path


def receipts(root: Path) -> list[dict[str, Any]]:
    paths = sorted((root / "data-manifests" / "t2" / "cli").glob("probe-*.json"))
    bodies = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    return sorted(bodies, key=lambda b: b.get("calls_before_this_run", -1))


def test_p01_the_environment_is_an_allowlist_with_auto_update_off() -> None:
    source = {"PATH": "/bin", "HOME": "/h", "ANTHROPIC_API_KEY": "x", "ANTHROPIC_BASE_URL": "x",
              "CLAUDE_EFFORT": "max", "MAX_THINKING_TOKENS": "9", "GH_TOKEN": "x"}  # fmt: skip
    assert probe.environment(source) == {"PATH": "/bin", "HOME": "/h", "DISABLE_AUTOUPDATER": "1",
                                         "CLAUDE_CODE_TOTAL_TOKENS_REMINDER": "off"}  # fmt: skip
    assert probe.in_session({"CLAUDE_CODE_OAUTH_TOKEN": "x", "PATH": "/bin"}) == []
    assert probe.in_session({"CLAUDE_CODE_OAUTH_TOKEN": "x", "CLAUDECODE": "1"}) == ["CLAUDECODE"]
    assert probe.in_session({"CLAUDE_CODE_OAUTH_TOKEN_X": "x"}) == ["CLAUDE_CODE_OAUTH_TOKEN_X"]


def test_p02_the_call_is_the_designs_and_the_user_message_is_not_in_argv() -> None:
    first = probe.PROBES[0]
    args = probe.command(first)
    flags = ("-p", "--verbose", "--include-partial-messages", "--strict-mcp-config",
             "--disable-slash-commands", "--no-session-persistence", "--safe-mode")  # fmt: skip
    for flag in flags:
        assert flag in args
    pairs = {args[i]: args[i + 1] for i in range(len(args) - 1)}
    assert pairs["--output-format"] == "stream-json"
    assert (pairs["--model"], pairs["--effort"], pairs["--tools"]) == (first.tier, "low", "")
    assert pairs["--system-prompt"] == render.system()
    assert pairs["--setting-sources"] == ""
    assert first.user not in args
    assert "--bare" not in args
    assert "--fallback-model" not in args
    plain = probe.Probe("x", first.tier, "Answer.", "u", safe_mode=False, setting_sources=False)
    assert "--safe-mode" not in probe.command(plain)
    assert "--setting-sources" not in probe.command(plain)


def test_p03_twelve_calls_on_the_three_tiers_with_no_t2_item() -> None:
    assert len(probe.PROBES) == probe.MAX_CALLS == 12
    assert probe.TIERS == ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")
    pairs = {(p.tier, p.effort) for p in probe.PROBES if p.user == probe.REASON}
    assert pairs == {(t, e) for t in probe.TIERS for e in ("low", "high")}
    for p in probe.PROBES:
        assert p.user in (probe.REASON, probe.READY, f"{probe.READY}\n{probe.PAD}")
    names = [p.name for p in probe.PROBES]
    assert len(set(names)) == len(names)


def test_p04_a_call_keeps_the_checks_fields_and_no_personal_value(tmp_path: Path) -> None:
    out = probe.call(probe.PROBES[0], probe.environment(os.environ), fake_claude(tmp_path))
    assert probe.succeeded(out)
    assert out["init"]["apiKeySource"] == "none"
    assert out["init"]["mcp_servers"] == {"length": 1, "entry_keys": ["name", "status"]}
    assert out["init"]["plugins"] == {"length": 1, "entry_keys": ["name", "path"]}
    assert out["answer"]["ready"] is False
    assert out["answer"]["length"] == 2
    errored = probe.call(probe.PROBES[6], probe.environment(os.environ),
                         fake_claude(tmp_path, error=True))  # fmt: skip
    text = json.dumps([out, errored])
    for value in PERSONAL:
        assert value not in text
    assert "x" * 50 not in text


def test_p05_the_time_out_kills_the_call(tmp_path: Path) -> None:
    started = time.monotonic()
    out = probe.call(probe.PROBES[0], probe.environment(os.environ),
                     fake_claude(tmp_path, sleep=True), timeout=1)  # fmt: skip
    assert out["timed_out"] is True
    assert not probe.succeeded(out)
    assert time.monotonic() - started < 15


@pytest.mark.parametrize("name", ["CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE"])
def test_p06_it_refuses_inside_a_claude_code_session(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for other in probe.in_session(os.environ):
        monkeypatch.delenv(other)
    monkeypatch.setenv(name, "1")
    assert probe.main(["--attest-extra-usage-off", "--claude", "/nonexistent"]) == 4


def test_p07_run_one_stops_after_a_call_run_two_completes_twelve_run_three_refuses(
    outside: Path,
) -> None:
    claude = fake_claude(outside)
    confirmed = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]
    assert probe.main(["--attest-extra-usage-off", "--claude", claude]) == 6
    assert probe.main(confirmed) == 0
    first, second = receipts(outside)
    assert len(first["calls"]) == 1
    assert "confirm it is the subscription" in first["stopped"]
    assert len(second["calls"]) == 11
    assert second["calls_before_this_run"] == 1
    made = [c["probe"] for r in (first, second) for c in r["calls"]]
    assert sorted(made) == sorted(p.name for p in probe.PROBES)
    assert second["effort_verdict"] == dict.fromkeys(probe.TIERS, "takes effect")
    unchanged = {"version": "9.9.9 (Claude Code)", "projects_files": 0}
    assert second["before"] == second["after"] == unchanged
    assert second["user_claude_md"] == {"exists": False, "bytes": 0}
    assert probe.main(confirmed) == 5
    with pytest.raises(SystemExit):
        probe.main(["--claude", claude])  # the attestation is required


def test_p08_the_effort_rule() -> None:
    def pair(tier: str, low: dict[str, Any], high: dict[str, Any]) -> list[dict[str, Any]]:
        short = tier.split("-")[1]
        ok = {"subtype": "success", "is_error": False, "model_usage_keys": [tier]}
        base = {"tier": tier, "exit_code": 0, "message_models": [tier], "result": ok}
        return [base | {"probe": f"{short}-low"} | low, base | {"probe": f"{short}-high"} | high]

    def tokens(n: int) -> dict[str, Any]:
        ok = {"subtype": "success", "is_error": False, "model_usage_keys": [probe.TIERS[0]]}
        return {"result": ok | {"usage": {"output_tokens": n}}}

    haiku = probe.TIERS[0]
    thought = {"message_blocks": [["thinking", "text"]]}
    plain = {"message_blocks": [["text"]]}
    assert probe.effort_verdict(pair(haiku, plain, thought))[haiku] == "takes effect"
    assert probe.effort_verdict(pair(haiku, tokens(10), tokens(13)))[haiku] == "takes effect"
    assert probe.effort_verdict(pair(haiku, tokens(10), tokens(12)))[haiku] == "not shown"
    assert probe.effort_verdict(pair(haiku, thought, thought))[haiku] == "not shown"
    assert probe.effort_verdict(pair(haiku, {"exit_code": 1}, thought))[haiku] == "rejected"
    names_effort = plain | {"stderr_names_effort": True}
    assert probe.effort_verdict(pair(haiku, names_effort, thought))[haiku] == "rejected"
    assert probe.effort_verdict([])[haiku] == "not run"


def test_p09_a_cli_that_exits_at_once_is_recorded_and_stops_the_run(outside: Path) -> None:
    claude = fake_claude(outside, exit_now=True)
    assert (
        probe.main(["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]) == 6
    )
    (body,) = receipts(outside)
    assert len(body["calls"]) == 1
    assert body["calls"][0]["exit_code"] == 3
    assert body["stopped"] == "haiku-low did not succeed"


def test_p10_an_auth_source_other_than_the_confirmed_one_stops_after_call_1(outside: Path) -> None:
    claude = fake_claude(outside, source="ANTHROPIC_API_KEY")
    assert (
        probe.main(["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]) == 6
    )
    (body,) = receipts(outside)
    assert len(body["calls"]) == 1
    assert "'ANTHROPIC_API_KEY'" in body["stopped"]


def test_p11_the_stream_shape_and_the_first_thinking_and_text_events(tmp_path: Path) -> None:
    high = next(p for p in probe.PROBES if p.effort == "high")
    out = probe.call(high, probe.environment(os.environ), fake_claude(tmp_path, stderr="warn\n"))
    assert out["stream"] == {"message_start": 1, "content_block_start/thinking": 1,
                             "content_block_delta/text_delta": 1}  # fmt: skip
    assert out["first_thinking_seconds"] is not None
    assert out["first_text_seconds"] is not None
    assert out["message_blocks"] == [["thinking", "text"]]
    assert out["thinking_keys"]["system/init"] == {"thinking": {"keys": ["budget"]}}
    assert (out["stderr_bytes"], out["stderr_names_effort"]) == (5, False)


def test_p12_the_planted_claude_md_shows_which_flags_keep_it_out(tmp_path: Path) -> None:
    env, claude = probe.environment(os.environ), fake_claude(tmp_path)
    by = {p.name: p for p in probe.PROBES}
    names = ("haiku-template-ready", "haiku-safe-mode-only", "haiku-setting-sources-only",
             "haiku-neither")  # fmt: skip
    canary = {name: probe.call(by[name], env, claude)["answer"]["canary"] for name in names}
    assert canary == {"haiku-template-ready": False, "haiku-safe-mode-only": False,
                      "haiku-setting-sources-only": False, "haiku-neither": True}  # fmt: skip


def test_p13_earlier_receipts_count_against_both_caps(outside: Path) -> None:
    """12 calls that reached a model or may have, and 14 launches in all (Y A-66, Y A-74)."""
    earlier = outside / "data-manifests" / "t2" / "cli"
    earlier.mkdir(parents=True)
    answered = [{"probe": f"old-{n}", "message_models": ["m"]} for n in range(10)]
    no_model = [{"probe": "haiku-low"}, {"probe": "haiku-low"}]
    claude = fake_claude(outside)
    args = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]
    for calls, code, made in (
        (
            [
                *answered,
                {"probe": "x", "message_models": ["m"]},
                {"probe": "y", "exit_code": "started"},
            ],
            5,
            0,
        ),
        ([*answered, *no_model, {"probe": "a"}, {"probe": "b"}], 5, 0),
        ([*answered, *no_model], 0, 2),
    ):
        for path in earlier.glob("probe-*"):
            path.unlink()
        (earlier / "probe-20261101T000000Z.json").write_text(
            json.dumps({"calls": calls}), encoding="utf-8")  # fmt: skip
        assert probe.main(args) == code
        bodies = [b for b in receipts(outside) if "calls_before_this_run" in b]
        assert sum(len(b["calls"]) for b in bodies) == made
    assert probe.remaining([*answered, *no_model, {"probe": "z", "message_models": ["m"]}]) == 1


def test_p14_a_cli_that_exits_before_reading_its_input_is_recorded_not_raised(
    tmp_path: Path,
) -> None:
    big = probe.Probe("big", probe.TIERS[0], "Answer.", "x" * (4 << 20))
    out = probe.call(big, probe.environment(os.environ), fake_claude(tmp_path, exit_now=True))
    assert (out["exit_code"], probe.succeeded(out)) == (3, False)


def test_p15_a_call_that_reached_no_model_counts_and_may_be_repeated(outside: Path) -> None:
    out = probe.call(probe.PROBES[0], probe.environment(os.environ),
                     fake_claude(outside, no_model=True))  # fmt: skip
    assert not probe.reached_model(out)
    names = [p.name for p in probe.planned([out], "none")]
    assert names == [p.name for p in probe.PROBES]  # a spare launch serves it (Y A-74)
    assert probe.reached_model({"first_stream_seconds": 0.5})  # a stream alone: not repeated
    assert probe.effort_verdict([out])[probe.TIERS[0]] == "not run"


def test_p16_a_dated_snapshot_of_the_tier_succeeds_and_is_marked_not_exact(outside: Path) -> None:
    claude = fake_claude(outside, suffix="-20260901")
    assert (
        probe.main(["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]) == 0
    )
    (body,) = [b for b in receipts(outside) if "calls_before_this_run" in b]
    assert all(probe.succeeded(c) and c["model_exact"] is False for c in body["calls"])
    for other in ("x", "-fast", "-2026090", "-202609011"):
        assert not probe.is_tier(f"{probe.TIERS[0]}{other}", probe.TIERS[0])


def test_p17_an_unreadable_earlier_receipt_stops_the_run(outside: Path) -> None:
    earlier = outside / "data-manifests" / "t2" / "cli"
    earlier.mkdir(parents=True)
    (earlier / "probe-20261101T000000Z.json").write_text("{not json", encoding="utf-8")
    claude = fake_claude(outside)
    assert (
        probe.main(["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]) == 5
    )
    assert [p.name for p in earlier.glob("probe-*")] == ["probe-20261101T000000Z.json"]


def test_p18_a_later_call_with_another_auth_source_stops_the_run(outside: Path) -> None:
    claude = fake_claude(outside, switch_after=2)
    assert (
        probe.main(["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]) == 6
    )
    (body,) = [b for b in receipts(outside) if "calls_before_this_run" in b]
    assert len(body["calls"]) == 3
    assert "'other'" in body["stopped"]


def test_p19_each_launch_is_on_the_receipt_before_it_starts(
    outside: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*_a: object) -> dict[str, object]:
        raise KeyboardInterrupt

    monkeypatch.setattr(probe, "call", interrupted)
    args = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", "/nonexistent"]
    with pytest.raises(KeyboardInterrupt):
        probe.main(args)
    (body,) = receipts(outside)
    assert body["calls"] == [{"probe": "haiku-low", "tier": probe.TIERS[0], "exit_code": "started"}]
    assert len(probe.calls_so_far(probe.OUT)) == 1


def test_p20_any_call_that_does_not_succeed_stops_the_run(outside: Path) -> None:
    claude = fake_claude(outside, fail=True)
    args = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", claude]
    assert probe.main(args) == 6
    (body,) = [b for b in receipts(outside) if "calls_before_this_run" in b]
    assert len(body["calls"]) == 1
    assert body["stopped"] == "haiku-low did not succeed"


@pytest.mark.usefixtures("outside")
def test_p21_a_second_run_at_the_same_time_is_refused() -> None:
    probe.OUT.mkdir(parents=True)
    held = os.open(probe.OUT, os.O_RDONLY)
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        args = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", "/nonexistent"]
        assert probe.main(args) == 5
    finally:
        os.close(held)
    assert not list(probe.OUT.glob("probe-*"))


def test_p22_ctrl_c_during_a_call_kills_the_cli_at_once(tmp_path: Path) -> None:
    claude = fake_claude(tmp_path, sleep=True)  # the fake sleeps 30 s
    timer = threading.Timer(1.0, os.kill, (os.getpid(), signal.SIGINT))
    timer.start()
    started = time.monotonic()
    try:
        with pytest.raises(KeyboardInterrupt):
            probe.call(probe.PROBES[0], probe.environment(os.environ), claude)
    finally:
        timer.cancel()  # a SIGINT never reaches a later test (m-14)
    assert time.monotonic() - started < 10


def test_p23_a_probe_tried_twice_without_a_model_is_not_tried_again() -> None:
    twice = [{"probe": "haiku-low"}, {"probe": "haiku-low", "exit_code": "started"}]
    assert "haiku-low" not in [p.name for p in probe.planned(twice, "none")]
    tier = probe.TIERS[0]
    aux: dict[str, Any] = {
        "probe": "haiku-low",
        "tier": tier,
        "exit_code": 0,
        "message_models": [tier],
        "result": {"subtype": "success", "is_error": False, "model_usage_keys": [tier, "x"]},
    }
    high = aux | {"probe": "haiku-high", "result": aux["result"] | {"model_usage_keys": [tier]}}
    assert probe.effort_verdict([aux, high])[tier] == "other model"


@pytest.mark.usefixtures("outside")
def test_p24_a_leftover_temporary_file_is_ignored_and_a_high_only_foreign_key_is_other() -> None:
    probe.OUT.mkdir(parents=True)
    (probe.OUT / ".write-1-2.tmp").write_text("{not json", encoding="utf-8")
    assert probe.calls_so_far(probe.OUT) == []
    tier = probe.TIERS[0]
    ok: dict[str, Any] = {"probe": "haiku-low", "tier": tier, "exit_code": 0,
        "message_models": [tier], "result": {"subtype": "success", "is_error": False,
        "model_usage_keys": [tier]}}  # fmt: skip
    high = ok | {"probe": "haiku-high", "result": ok["result"] | {"model_usage_keys": [tier, "x"]}}
    assert probe.effort_verdict([ok, high])[tier] == "other model"


def test_p25_a_time_out_counts_and_a_receipt_that_cannot_be_created_refuses(
    outside: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert probe.counted({"probe": "haiku-low", "timed_out": True})  # it may have reached one

    def no_link(*_a: object) -> None:
        raise PermissionError

    monkeypatch.setattr("tools.t2.probe.os.link", no_link)
    args = ["--attest-extra-usage-off", "--auth-source", "none", "--claude", fake_claude(outside)]
    assert probe.main(args) == 5
    assert not list(probe.OUT.glob("probe-*"))
    assert not list(probe.OUT.glob(".write-*"))


def test_p26_the_clis_own_synthetic_reply_did_not_reach_a_model() -> None:
    """Jeff's run 1 (2026-11-12): not logged in, the CLI answered `<synthetic>` with no API time
    and no tokens. That call reached no model: it draws on a spare launch and is repeated."""
    res: dict[str, Any] = {"subtype": "success", "is_error": True, "duration_api_ms": 0,
                           "usage": {"input_tokens": 0, "output_tokens": 0},
                           "model_usage_keys": []}  # fmt: skip
    seen: dict[str, Any] = {
        "probe": "haiku-low", "tier": probe.TIERS[0], "exit_code": 1, "timed_out": False,
        "message_models": ["<synthetic>"], "first_stream_seconds": None,
        "usage": [{"input_tokens": 0, "output_tokens": 0}], "result": res,
    }  # fmt: skip
    assert probe.no_api_call(seen)
    assert not probe.reached_model(seen)
    assert not probe.counted(seen)
    assert "haiku-low" in [p.name for p in probe.planned([seen], "none")]
    no_api_time = {k: v for k, v in res.items() if k != "duration_api_ms"}
    for change in ({"message_models": ["<synthetic>", probe.TIERS[0]]},
                   {"first_stream_seconds": 0.4},
                   {"result": res | {"duration_api_ms": 12}},
                   {"result": res | {"usage": {"input_tokens": 3}}},
                   {"result": res | {"model_usage_keys": [probe.TIERS[0]]}},
                   {"usage": [{"input_tokens": 0, "output_tokens": 1}]},
                   {"result": no_api_time}):  # fmt: skip
        assert probe.reached_model(seen | change), change  # any sign of a model still counts
