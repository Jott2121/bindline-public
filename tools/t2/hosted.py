"""T2's Claude tiers through the Claude Code CLI: the call and its outcome (hosted-cli-design.md).

`classify` reads one call's stream by its structured fields under the design's outcome table (T2
lines 60 and 63-67, with the CLI rows found in review). One reply is one `message.id`, and only
the model's first reply is scored: a reply the model stopped itself is the answer, a cut is
"truncated", a refusal is the empty answer, a resent reply with no stop is a fault, and text the
CLI prompts for is never scored. Shapes: CLI 2.1.323's code (Fable, #168), not all yet seen run.
"""

import contextlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from tools.t2 import probe

TIMEOUT = probe.TIMEOUT  # 600 s, T2 line 64
RETRIES = 2  # faults only, line 60
PAUSES = (5.0, 30.0)  # seconds before each retry, so a passing hiccup can clear
TOKEN_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                "output_tokens")  # fmt: skip

Outcome = Literal["answer", "timeout", "fault"]
H3 = Literal["pin", "other_answer", "other_key"]


@dataclass(frozen=True)
class Raw:
    lines: list[str]
    timed_out: bool
    exit_code: int | None
    seconds: float
    error: str | None = None  # an OSError's type name, if the launch failed


@dataclass(frozen=True)
class Call:
    tier: str
    outcome: Outcome
    answer: str | None  # the final text of an answer; None otherwise
    reason: str | None  # why a call is a fault or a time-out
    halt: bool  # a usage limit was seen: the run halts until the reset
    h3: H3
    message_models: list[str]
    usage_keys: list[str]
    tokens: dict[str, int]
    thinking_tokens: int | None
    seconds: float
    resets_at: int | None = None  # a usage limit's reset time, when the event gives one
    attempts: int = 1
    faults: list[str] = field(default_factory=list)  # the reason of every faulted attempt


def _events(lines: Sequence[str]) -> list[dict[str, Any]]:
    out = []
    for line in lines:
        with contextlib.suppress(json.JSONDecodeError):
            event = json.loads(line)
            if isinstance(event, dict):
                out.append(event)
    return out


def _tokens(usage: object) -> dict[str, int]:
    if not isinstance(usage, dict):
        return {}
    return {k: usage[k] for k in TOKEN_FIELDS if isinstance(usage.get(k), int)}


def _own(event: dict[str, Any], message: dict[str, Any]) -> bool:
    """A message the CLI wrote itself: `<synthetic>`, or marked as an API error message."""
    return (message.get("model") == probe.SYNTHETIC or event.get("is_api_error_message") is True
            or bool(event.get("error")))  # fmt: skip


def _dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


CUTS = ("output_limit", "context_window")  # the CLI's truncation markers (`api_error_params.cut`)
LIMITS = ("max_tokens", "model_context_window_exceeded")  # a cut, as a stop reason
SELF = ("end_turn", "stop_sequence", "tool_use")  # the model ended its reply itself


def classify(raw: Raw, tier: str) -> Call:  # noqa: PLR0911, PLR0912, PLR0915 - one per table row
    events = _events(raw.lines)
    models: list[str] = []  # every assistant message's model, the CLI's own included
    replies: dict[str, list[dict[str, Any]]] = {}  # message id -> the model's blocks, in order
    stops: dict[str, str] = {}  # message id -> its stop reason (the first one given)
    current = ""  # the id of the reply being streamed
    started: list[str] = []  # reply ids in the order the stream starts them (a reply with no
    # content block has no assistant event, only its stream)
    answering: list[str] = []  # the models of messages a model wrote
    markers: list[dict[str, Any]] = []  # the CLI's own assistant events
    usage: object = None  # the last model message's usage (one reply repeats its counts)
    output = reasked = refused = fallback = rejected = False
    resets_at: int | None = None
    thinking: int | None = None
    result: dict[str, Any] | None = None
    for event in events:
        kind, sub, message = event.get("type"), event.get("subtype"), event.get("message")
        if kind == "stream_event":
            output = True
            inner = _dict(event.get("event"))
            if inner.get("type") == "message_start" and _dict(inner.get("message")).get("id"):
                current = str(inner["message"]["id"])
                started += [current] if current not in started and result is None else []
            if (ends := _dict(inner.get("delta")).get("stop_reason")) and current:
                stops.setdefault(current, str(ends))
        elif kind == "assistant" and isinstance(message, dict):
            models.append(str(message.get("model")))
            if _own(event, message):
                markers.append(event)
            elif result is None:  # a message after the result does not count
                answering.append(str(message.get("model")))
                content = message.get("content")
                blocks = [b for b in content if isinstance(b, dict)] if isinstance(
                    content, list) else []  # fmt: skip
                replies.setdefault(str(message.get("id")), []).extend(blocks)
                usage, output = message.get("usage"), True
        elif kind == "user" and event.get("isSynthetic") is True:
            reasked = True  # the CLI prompted the model again, with text of its own
        elif kind == "system" and sub == "model_refusal_no_fallback":
            refused = True
        elif kind == "system" and sub == "model_refusal_fallback":
            fallback = True  # another model would answer: stop the run, as H3 does
        elif kind == "rate_limit_event":
            info = event.get("rate_limit_info")
            if isinstance(info, dict) and info.get("status") == "rejected":
                rejected = True
                given = info.get("resetsAt")  # an assumed name: no limit has been seen yet
                if isinstance(given, int) and not isinstance(given, bool):
                    resets_at = given  # a later event without one keeps the earlier time
        elif kind == "system" and sub == "thinking_tokens":
            if isinstance(event.get("estimated_tokens"), int):
                thinking = event["estimated_tokens"]
        elif kind == "result":
            result = event  # the last result counts
    usage_keys = sorted(result["modelUsage"]) if result and isinstance(
        result.get("modelUsage"), dict) else []  # fmt: skip
    if fallback or any(not probe.is_tier(m, tier) for m in answering):
        h3: H3 = "other_answer"
    elif any(not probe.is_tier(m, tier) for m in usage_keys):
        h3 = "other_key"
    else:
        h3 = "pin"
    limited = rejected or bool(result and result.get("api_error_status") == 429)  # noqa: PLR2004
    tokens = _tokens(result.get("usage") if result else usage)
    first_id = started[0] if started else ""
    stop = stops.get(first_id)  # how the model's first reply ended, if the stream says
    alone = len(started) == 1 and not reasked  # no other reply, no re-ask: CLI signals are its
    # with no stop of the first reply shown, the CLI's signals count only when it stands alone
    signal_cut = stop is None and alone and any(
        _dict(e.get("api_error_params")).get("cut") in CUTS for e in markers)  # fmt: skip
    signal_refusal = stop is None and refused and len(started) <= 1
    success = bool(result and result.get("is_error") is False
                   and result.get("subtype") == "success")  # fmt: skip
    first = replies.get(first_id, [])
    text = "".join(str(b.get("text", "")) for b in first if b.get("type") == "text")
    if any(b.get("type") == "tool_use" for b in first):
        text = ""  # a tool attempt is the empty answer

    def call(outcome: Outcome, reason: str | None, answer: str | None = None) -> Call:
        return Call(tier, outcome, answer, reason, limited, h3, models, usage_keys, tokens,
                    thinking, raw.seconds, resets_at=resets_at)  # fmt: skip

    if raw.error:
        return call("fault", f"launch failed ({raw.error})")
    ended = result is not None or raw.timed_out  # not a crash before the CLI finished
    hang = ("time-out after the result" if result else "time-out after the reply ended") if (
        raw.timed_out) else None  # fmt: skip
    # the first reply's own stop decides first, whatever the CLI did next
    if ended and stop == "refusal" and not fallback:  # the table says "refused included"
        return call("answer", "refused", "")
    if ended and stop in LIMITS:  # the first reply hit its limit; a re-ask after it is not scored
        return call("answer", "truncated", text)
    if ended and stop in SELF:  # the model ended its first reply itself
        return call("answer", hang, text)
    if any(r not in started for r in replies):  # no stop, no id or no stream start: fail closed
        return call("fault", "a reply without its stream start")
    if ended and signal_refusal and not fallback:
        return call("answer", "refused", "")
    if ended and signal_cut:
        return call("answer", "truncated", text)
    if stop is None and alone and not markers and success and (raw.exit_code == 0 or raw.timed_out):
        return call("answer", hang, text)  # one reply with no stop shown, and a success
    if limited:
        return call("fault", "usage limit")
    if len(started) > 1 or reasked:  # a resent reply or a re-ask, the first not ended by itself
        return call("fault", "more than one reply in one call")
    if markers:  # an error the CLI reported itself, result or not
        return call("fault", "the CLI added its own message")
    if stop not in (None, "refusal", *SELF, *LIMITS):  # a stop the outcome table does not name
        return call("fault", f"a stop the table does not name ({stop})")
    if raw.timed_out and result is None:
        if output:
            return call("timeout", "time-out after the first model output")
        return call("fault", "time-out before any model output")
    if result is None:
        return call("fault", f"no result (exit {raw.exit_code})")
    if raw.timed_out:  # a result came, so the model was no longer responding (line 64)
        return call("fault", "time-out after a result that is not an answer")
    if not replies:
        return call("fault", "no reply from a model before the result")
    if not success:
        status = result.get("api_error_status")
        return call("fault", f"error result ({result.get('subtype')}, status {status})")
    return call("fault", f"exit {raw.exit_code} after a success result")


def command(tier: str, effort: str, system: str, claude: str = "claude") -> list[str]:
    """The design's call, with both context flags (the probe showed either removes the user
    context, H1). No `--bare`, `--fallback-model` or `--max-turns`; the item goes on stdin."""
    return [claude, "-p", "--output-format", "stream-json", "--verbose",
            "--include-partial-messages", "--model", tier, "--effort", effort,
            "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--mcp-config",
            '{"mcpServers": {}}', "--disable-slash-commands", "--no-session-persistence",
            "--setting-sources", "", "--safe-mode"]  # fmt: skip


def launch(argv: list[str], user: str, env: Mapping[str, str], timeout: float) -> Raw:
    """One process group in a new empty directory outside any repository, the item text on
    stdin. The time-out kills the whole group, and so does any exit, Ctrl-C included (H6)."""
    cwd = tempfile.mkdtemp(prefix="t2-hosted-")
    lines: list[str] = []
    fired: list[bool] = []
    code: int | None = None
    started = time.monotonic()
    try:
        with subprocess.Popen(argv, cwd=cwd, env=dict(env), text=True, encoding="utf-8",  # noqa: S603 - fixed binary, arguments built here
                              errors="replace", stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              start_new_session=True) as proc:  # fmt: skip
            if proc.stdin is None or proc.stdout is None:
                raise RuntimeError("no pipes")  # pragma: no cover - PIPE always gives them

            def kill() -> None:
                fired.append(True)
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid, signal.SIGKILL)

            timer = threading.Timer(timeout, kill)
            timer.start()
            try:
                with contextlib.suppress(BrokenPipeError):
                    proc.stdin.write(user)
                    proc.stdin.close()
                lines.extend(proc.stdout)
                code = proc.wait()
            finally:  # nothing of the group outlives the call
                timer.cancel()
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGKILL)
    except OSError as exc:
        seconds = round(time.monotonic() - started, 3)
        return Raw(
            lines, timed_out=False, exit_code=None, seconds=seconds, error=type(exc).__name__
        )
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    return Raw(lines, bool(fired), code, round(time.monotonic() - started, 3))


class InSessionError(RuntimeError):
    pass


Runner = Callable[[list[str], str, Mapping[str, str], float], Raw]


def chat(  # noqa: PLR0913 - the call's parts, plus the seams the tests use
    tier: str, system: str, user: str, effort: str = "low", *, claude: str = "claude",
    timeout: float = TIMEOUT, source: Mapping[str, str] | None = None, run: Runner = launch,
    sleep: Callable[[float], None] = time.sleep,
) -> Call:  # fmt: skip
    """One item on one tier, refused inside a Claude Code session. A fault is retried up to
    twice (line 60), after a pause; an answer or a time-out never is. A usage limit or an H3
    failure ends the item at once, for the run to halt or stop on (`halt`, `h3`)."""
    origin = os.environ if source is None else source
    if names := probe.in_session(origin):
        raise InSessionError(f"refused: inside a Claude Code session ({', '.join(names)} set)")
    env = probe.environment(origin)
    faults: list[str] = []
    for attempt in range(1, RETRIES + 2):
        call = classify(run(command(tier, effort, system, claude), user, env, timeout), tier)
        if call.outcome == "fault":
            faults.append(call.reason or "")
        if call.outcome != "fault" or call.halt or call.h3 != "pin" or attempt > RETRIES:
            return replace(call, attempts=attempt, faults=faults)
        sleep(PAUSES[attempt - 1])
    raise AssertionError("unreachable")  # pragma: no cover
