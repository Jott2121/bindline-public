"""Tests for tools/t2/hosted.py part 2, IDs HC-01..HC-10 (docs/t2/hosted-cli-design.md, "The
call", H6): the CLI's arguments, its environment and directory, the process-group kill and the
retries. A fake `claude` executable stands in for the CLI; no model is called."""

import json
import os
import signal
import stat
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tools.t2 import hosted

TIER = "claude-sonnet-5-5"
Fake = Callable[..., tuple[str, Path]]
FAKE = """#!{python}
import json, os, subprocess, sys, time
cfg = json.load(open({cfg!r}))
user = sys.stdin.read()
rec = {{"argv": sys.argv[1:], "stdin": user, "env": sorted(os.environ), "cwd": os.getcwd(),
        "cwd_files": os.listdir(".")}}
with open({cfg!r} + ".calls", "a") as f:
    f.write(json.dumps(rec) + "\\n")
n = sum(1 for _ in open({cfg!r} + ".calls"))
for event in cfg["runs"][min(n, len(cfg["runs"])) - 1]:
    if event == "SLEEP":
        if cfg.get("child"):
            out = subprocess.DEVNULL if cfg.get("quiet") else None  # a quiet child holds no pipe
            sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
            child = subprocess.Popen(sleeper, stdout=out)
            open(cfg["child"], "w").write(str(child.pid))
        sys.stdout.flush()
        time.sleep(60)
    print(json.dumps(event), flush=True)
sys.exit(cfg.get("exit", 0))
"""
START = {"type": "stream_event", "event": {"type": "message_start", "message": {"id": "M1"}}}


def text(model: str = TIER) -> dict[str, Any]:
    content = [{"type": "text", "text": "42"}]
    return {"type": "assistant", "message": {"id": "M1", "model": model, "content": content}}


TEXT = text()
END = {"type": "stream_event", "event": {"type": "message_delta",
                                         "delta": {"stop_reason": "end_turn"}}}  # fmt: skip
RESULT = {"type": "result", "subtype": "success", "is_error": False, "result": "42",
          "usage": {"input_tokens": 2}, "modelUsage": {TIER: {}}}  # fmt: skip
ANSWER = [START, TEXT, END, RESULT]
ENV = {"PATH": os.environ.get("PATH", ""), "HOME": "/nonexistent", "SECRET_THING": "x",
       "ANTHROPIC_BASE_URL": "http://x", "LANG": "C"}  # fmt: skip


@pytest.fixture
def fake(tmp_path: Path) -> Fake:
    def make(
        *runs: list[Any], exit_code: int = 0, child: bool = False, quiet: bool = False
    ) -> tuple[str, Path]:
        cfg = tmp_path / "cfg.json"
        body: dict[str, Any] = {"runs": list(runs), "exit": exit_code}
        if child:
            body["child"] = str(tmp_path / "child.pid")
            body["quiet"] = quiet
        cfg.write_text(json.dumps(body))
        Path(str(cfg) + ".calls").unlink(missing_ok=True)  # a new fake starts a new log
        exe = tmp_path / "claude"
        exe.write_text(FAKE.format(python=sys.executable, cfg=str(cfg)))
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        return str(exe), cfg

    return make


def calls(cfg: Path) -> list[dict[str, Any]]:
    path = Path(str(cfg) + ".calls")
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def chat(exe: str, **kw: Any) -> tuple[hosted.Call, list[float]]:
    pauses: list[float] = []
    call = hosted.chat(TIER, "SYSTEM", "the item text", claude=exe, source=ENV,
                       sleep=pauses.append, **kw)  # fmt: skip
    return call, pauses


def test_hc01_the_call_has_the_design_flags_and_no_item() -> None:
    argv = hosted.command(TIER, "low", "SYSTEM", claude="/x/claude")
    assert argv[:2] == ["/x/claude", "-p"]
    for flag, value in (("--model", TIER), ("--effort", "low"), ("--system-prompt", "SYSTEM"),
                        ("--tools", ""), ("--setting-sources", ""),
                        ("--output-format", "stream-json"),
                        ("--mcp-config", '{"mcpServers": {}}')):  # fmt: skip
        assert argv[argv.index(flag) + 1] == value
    flags = {"--safe-mode", "--no-session-persistence", "--disable-slash-commands",
             "--strict-mcp-config", "--verbose", "--include-partial-messages"}  # fmt: skip
    assert flags <= set(argv)
    assert not {"--bare", "--fallback-model", "--max-turns", "--system-prompt-file"} & set(argv)


def test_hc02_one_answer_one_launch_the_item_on_stdin(fake: Fake) -> None:
    exe, cfg = fake(ANSWER)
    call, pauses = chat(exe)
    assert (call.outcome, call.answer, call.attempts, call.faults, pauses) == (
        "answer", "42", 1, [], [])  # fmt: skip
    (rec,) = calls(cfg)
    assert rec["stdin"] == "the item text"
    assert "the item text" not in " ".join(rec["argv"])
    assert rec["argv"] == hosted.command(TIER, "low", "SYSTEM", claude=exe)[1:]


def test_hc03_the_environment_is_the_allowlist_in_an_empty_directory(fake: Fake) -> None:
    exe, cfg = fake(ANSWER)
    chat(exe)
    (rec,) = calls(cfg)
    assert "SECRET_THING" not in rec["env"]
    passed = [k for k in rec["env"] if k.startswith(("ANTHROPIC_", "CLAUDE_"))]
    assert passed == ["CLAUDE_CODE_TOTAL_TOKENS_REMINDER"]  # only the pin, never a key
    assert "DISABLE_AUTOUPDATER" in rec["env"]
    assert rec["cwd_files"] == []
    assert not Path(rec["cwd"]).exists()  # removed after the call
    assert not Path(rec["cwd"]).resolve().is_relative_to(Path.cwd().resolve())


def test_hc04_refuses_inside_a_session(fake: Fake) -> None:
    exe, cfg = fake(ANSWER)
    with pytest.raises(hosted.InSessionError, match="CLAUDECODE"):
        hosted.chat(TIER, "S", "u", claude=exe, source={**ENV, "CLAUDECODE": "1"})
    assert calls(cfg) == []


def test_hc05_a_fault_is_retried_twice_after_pauses(fake: Fake) -> None:
    exe, cfg = fake([START], [START], ANSWER)
    call, pauses = chat(exe)
    assert (call.outcome, call.answer, call.attempts) == ("answer", "42", 3)
    assert call.faults == ["no result (exit 0)"] * 2
    assert (pauses, len(calls(cfg))) == (list(hosted.PAUSES), 3)
    exe, cfg = fake([START], exit_code=1)
    call, pauses = chat(exe)
    assert (call.outcome, call.attempts, call.faults) == ("fault", 3, ["no result (exit 1)"] * 3)
    assert (pauses, len(calls(cfg))) == (list(hosted.PAUSES), 3)


def test_hc06_an_answer_a_limit_or_an_h3_failure_is_never_retried(fake: Fake) -> None:
    limit = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}}
    other = text("claude-haiku-5-5")
    for run, outcome in (([START, limit], "fault"), ([START, other, RESULT], "fault"),
                         ([START, other, END, RESULT], "answer")):  # fmt: skip
        exe, cfg = fake(run, exit_code=1)
        call, pauses = chat(exe)
        assert (call.outcome, call.attempts, pauses, len(calls(cfg))) == (outcome, 1, [], 1)


def test_hc07_a_time_out_after_output_is_an_error_not_retried(fake: Fake) -> None:
    exe, cfg = fake([START, TEXT, "SLEEP"])
    call, pauses = chat(exe, timeout=1.0)
    assert (call.outcome, call.reason, call.attempts) == (
        "timeout", "time-out after the first model output", 1)  # fmt: skip
    assert (pauses, len(calls(cfg))) == ([], 1)


def test_hc08_a_time_out_before_output_is_a_fault(fake: Fake) -> None:
    exe, _ = fake(["SLEEP"])
    call, _ = chat(exe, timeout=1.0)
    assert (call.outcome, call.attempts) == ("fault", 3)
    assert call.faults == ["time-out before any model output"] * 3


def _gone(pid: int) -> bool:
    """The child has exited, or is killed and not yet reaped. If it is reaped after the signal
    check, opening its stat file fails (FileNotFoundError, seen in CI on #243) or reading it does
    (ESRCH, a ProcessLookupError): that is gone too. Where there is no /proc (macOS), only the
    signal check decides, so a live child is never taken as gone."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:
        stat_line = Path(f"/proc/{pid}/stat").read_text()
    except (FileNotFoundError, ProcessLookupError):
        return Path("/proc").is_dir()
    return stat_line.rsplit(")", 1)[1].split()[0] == "Z"  # the state follows "(name)"


@pytest.mark.parametrize("error", [FileNotFoundError, ProcessLookupError])
@pytest.mark.parametrize(("has_proc", "gone"), [(True, True), (False, False)])
def test_hc09_gone_reads_a_missing_stat_file_by_whether_proc_exists(
    monkeypatch: pytest.MonkeyPatch, *, error: type[OSError], has_proc: bool, gone: bool
) -> None:
    """The guard in `_gone` (#244 m-5): a live pid whose stat file cannot be opened
    (FileNotFoundError) or read (ESRCH, ProcessLookupError) is gone only where /proc exists
    (reaped in between); without /proc (macOS) it is never taken as gone."""

    def unreadable(_self: Path) -> str:
        raise error

    monkeypatch.setattr(os, "kill", lambda _pid, _sig: None)  # the signal check finds it alive
    monkeypatch.setattr(Path, "read_text", unreadable)
    monkeypatch.setattr(Path, "is_dir", lambda _self: has_proc)
    assert _gone(12345) is gone


@pytest.mark.parametrize("quiet", [False, True], ids=["child-holds-stdout", "quiet-child"])
def test_hc09_the_time_out_kills_the_process_group(
    fake: Fake, tmp_path: Path, *, quiet: bool
) -> None:
    """A child that holds stdout is caught by the 20 s bound if the group kill is missing; a quiet
    child holds no pipe, so only the loop below catches it (#244 m-3)."""
    exe, _ = fake([START, TEXT, "SLEEP"], child=True, quiet=quiet)
    started = time.monotonic()
    chat(exe, timeout=1.0)
    assert time.monotonic() - started < 20
    pid = int((tmp_path / "child.pid").read_text())
    for _ in range(50):
        if _gone(pid):
            break
        time.sleep(0.1)
    else:
        os.kill(pid, signal.SIGKILL)
        pytest.fail("the child outlived the call")


def test_hc10_a_launch_that_fails_is_a_fault(tmp_path: Path) -> None:
    call, pauses = chat(str(tmp_path / "missing"))
    assert (call.outcome, call.reason, call.attempts) == (
        "fault", "launch failed (FileNotFoundError)", 3)  # fmt: skip
    assert pauses == list(hosted.PAUSES)
