"""Tests for tools/t2/hosted.py part 1, IDs HO-01..HO-10 (docs/t2/hosted-cli-design.md, the
outcome table). Streams follow CLI 2.1.323's shapes; no process runs and no model is called."""
# ruff: noqa: RUF005 - a stream reads best as replies joined in order

import json
from typing import Any

import pytest
from tools.t2 import hosted, probe

TIER = "claude-sonnet-5-5"
TOKENS = {"input_tokens": 2, "cache_creation_input_tokens": 365,
          "cache_read_input_tokens": 1198, "output_tokens": 103}  # fmt: skip
INIT = {"type": "system", "subtype": "init", "model": TIER}
REASK = {"type": "user", "isSynthetic": True, "message": {"content": "Output token limit hit."}}
NOFALL = {"type": "system", "subtype": "model_refusal_no_fallback"}
OWN, NONE, MORE = ("the CLI added its own message", "no reply from a model before the result",
                   "more than one reply in one call")  # fmt: skip


def say(*blocks: str, model: str = TIER, mid: str = "M1", usage: dict[str, int] | None = None,
        **event: Any) -> dict[str, Any]:  # fmt: skip
    """An assistant event; a block "t:<text>" is text, any other name a block of that type."""
    content = [{"type": "text", "text": b[2:]} if b.startswith("t:") else {"type": b}
               for b in blocks]  # fmt: skip
    message = {"id": mid, "model": model, "content": content, "usage": usage or {}}
    return {"type": "assistant", **event, "message": message}


def start(mid: str = "M1") -> dict[str, Any]:
    return {"type": "stream_event", "event": {"type": "message_start", "message": {"id": mid}}}


def delta(stop: str) -> dict[str, Any]:
    return {"type": "stream_event", "event": {"type": "message_delta",
                                              "delta": {"stop_reason": stop}}}  # fmt: skip


def reply(*blocks: str, mid: str = "M1", stop: str | None = None, **kw: Any) -> list[Any]:
    """One reply as the stream gives it: its start, its blocks' events, then its stop."""
    return [start(mid), *([say(*blocks, mid=mid, **kw)] if blocks else []),
            *([delta(stop)] if stop else [])]  # fmt: skip


def marker(error: str = "max_output_tokens", **event: Any) -> dict[str, Any]:
    return say("t:API Error", model=probe.SYNTHETIC, mid="X", is_api_error_message=True,
               error=error, **event)  # fmt: skip


def result(text: object = "the CLI's text", *, subtype: str = "success", is_error: bool = False,
           keys: tuple[str, ...] = (TIER,), **extra: Any) -> dict[str, Any]:  # fmt: skip
    usage = {**TOKENS, "x": "y"}
    return {"type": "result", "subtype": subtype, "is_error": is_error, "result": text,
            "usage": usage, "modelUsage": {k: {} for k in keys}, **extra}  # fmt: skip


def classify(events: list[Any], *, exit_code: int | None = 0, timed_out: bool = False,
             error: str | None = None) -> hosted.Call:  # fmt: skip
    lines = [e if isinstance(e, str) else json.dumps(e) + "\n" for e in events]
    raw = hosted.Raw(lines, timed_out=timed_out, exit_code=exit_code, seconds=1.5, error=error)
    return hosted.classify(raw, TIER)


ANSWER = [INIT, start(), say("thinking"), say("t:4", "t:2")]  # one reply, its stop not shown


def test_ho01_one_reply_is_the_answer_never_the_clis_text() -> None:
    call = classify([*ANSWER, delta("end_turn"), result()])
    assert (call.outcome, call.answer, call.reason, call.h3) == ("answer", "42", None, "pin")
    assert call.tokens == TOKENS  # the non-integer field is dropped
    assert (call.usage_keys, call.message_models, call.seconds) == ([TIER], [TIER, TIER], 1.5)
    assert (call.thinking_tokens, call.resets_at, call.halt) == (None, None, False)
    assert classify([*ANSWER, result()]).answer == "42"  # no stop shown, one reply, a success
    call = classify([*ANSWER, result()], exit_code=None, timed_out=True)
    assert (call.outcome, call.answer, call.reason) == ("answer", "42", "time-out after the result")


@pytest.mark.parametrize(("events", "answer"), [
    (reply("t:4", stop="stop_sequence"), "4"),
    (reply("t:ok", "tool_use", stop="tool_use") + [REASK] + reply("t:x", mid="M2"), ""),
    (reply(stop="tool_use") + reply("t:x", mid="M2"), ""),  # a tool attempt with no block
    (reply("thinking", stop="end_turn") + [REASK] + reply("t:x", mid="M2"), ""),  # empty
    (reply(stop="end_turn") + [REASK] + reply("t:x", mid="M2"), ""),  # no block: no event
    (reply(stop="end_turn") + reply("t:second", mid="M2"), ""),  # a silent resend
    (reply(stop="end_turn") + [REASK] + reply(mid="M2", stop="end_turn")
     + [marker("empty_completion")], ""),
    (reply("t:4", stop="end_turn") + [REASK] + reply("t:x", mid="M2", stop="refusal") + [NOFALL],
     "4"),  # a later reply's refusal is not the first reply's
    (reply("t:4", stop="stop_sequence") + [marker("server_error")], "4"),  # the model had ended
    (reply("t:4", model=f"{TIER}-20260901"), "4"),
    (reply(stop="end_turn") + [REASK, say("t:x", mid="M2")], ""),  # an unstarted resend
    (reply("t:4", stop="end_turn") + [NOFALL], "4"),  # the notice after an own stop
    ([*reply("t:4"), say("t:2")], "42"),  # one block per event, as the CLI sends them
    (reply(), ""),  # one reply, no block, no stop shown, and a success
    (reply("t:4") + [{"type": "user"}, {"type": "stream_event", "event": "x"}], "4"),
])  # fmt: skip
def test_ho02_the_first_replys_own_stop_decides(events: list[Any], answer: str) -> None:
    call = classify([INIT, *events, result()])
    assert (call.outcome, call.answer, call.h3) == ("answer", answer, "pin")


@pytest.mark.parametrize(("events", "answer"), [
    (reply("t:4", stop="max_tokens") + [marker(api_error_params={"cut": "output_limit"}),
                                        result(is_error=True)], "4"),  # recovery exhausted
    (reply("t:4") + [marker(api_error_params={"cut": "context_window"}), result(is_error=True)],
     "4"),
    (reply("t:4") + [marker(api_error_params={"cut": "output_limit"}), result(is_error=True)], "4"),
    (reply("t:4", stop="model_context_window_exceeded") + [REASK] + reply("t:x", mid="M2")
     + [result()], "4"),  # recovered: the continuation is never scored
    (reply("t:4", stop="max_tokens") + [REASK] + reply("t:x", mid="M2"), "4"),  # then a hang
    (reply("t:4", stop="max_tokens") + [REASK] + reply(mid="M2", stop="refusal") + [NOFALL,
                                                                          result()], "4"),
    (reply(stop="max_tokens") + [result()], ""),
    (reply("t:4", stop="max_tokens") + [REASK, say("t:x", mid="M2"), result()], "4"),
])  # fmt: skip
def test_ho03_truncation_scores_the_first_reply_only(events: list[Any], answer: str) -> None:
    timed_out = events[-1].get("type") != "result"
    for code in (0, 1):
        call = classify([INIT, *events], exit_code=code, timed_out=timed_out)
        assert (call.outcome, call.answer, call.reason) == ("answer", answer, "truncated")
    if not timed_out:
        assert classify([INIT, *events[:-1]], exit_code=1).outcome == "fault"  # a crash


def test_ho04_a_refusal_is_the_empty_answer_and_a_fallback_stops_the_run() -> None:
    stop = [INIT, *reply("t:par", stop="refusal"), marker(error="unknown")]
    for events in (stop, [INIT, *reply("t:par"), NOFALL], [INIT, NOFALL]):
        call = classify([*events, result(is_error=True)], exit_code=1)
        assert (call.outcome, call.answer, call.reason) == ("answer", "", "refused")
    assert classify(stop, exit_code=1).reason == OWN  # a crash after the CLI's own error
    fall = {"type": "system", "subtype": "model_refusal_fallback"}
    call = classify([*stop, fall, *reply("t:4", mid="M2", model="claude-opus-5-5"), result()])
    assert (call.outcome, call.h3, classify([*stop, fall, result()]).h3) == (
        "fault", "other_answer", "other_answer")  # fmt: skip
    after = [INIT, *reply("t:4"), *reply(mid="M2"), NOFALL, result(is_error=True)]
    assert classify(after, exit_code=1).reason == MORE  # a refusal with two replies is no one's
    assert classify([INIT, *reply("t:par"), NOFALL], exit_code=1).outcome == "fault"  # a crash
    call = classify([INIT, *reply("t:4"), NOFALL, result()])  # the notice beats a lone success
    assert (call.outcome, call.answer, call.reason) == ("answer", "", "refused")
    unstarted = [INIT, *reply("t:4"), say("t:x", mid="M2"), NOFALL, result()]
    assert classify(unstarted).reason == "a reply without its stream start"


def test_ho05_timeouts() -> None:
    def timed(events: list[Any]) -> hosted.Call:
        return classify(events, exit_code=None, timed_out=True)

    for events in ([INIT, start()], [INIT, *reply("t:4")]):
        assert (timed(events).outcome, timed(events).reason) == (
            "timeout", "time-out after the first model output")  # fmt: skip
    for events in ([INIT], []):
        assert timed(events).reason == "time-out before any model output"
    assert timed([INIT, say("t:x", model=probe.SYNTHETIC)]).reason == OWN
    zero = timed([INIT, *reply(stop="end_turn"), REASK, *reply("t:x", mid="M2")])
    assert (zero.answer, zero.reason) == ("", "time-out after the reply ended")
    assert timed([*ANSWER, REASK]).reason == MORE  # a re-ask wins over the time-out
    assert timed([*ANSWER, marker("server_error")]).reason == OWN  # so does the CLI's error
    for res in (result(subtype="error_during_execution", is_error=True), result(is_error=True)):
        assert timed([*ANSWER, res]).reason == "time-out after a result that is not an answer"


@pytest.mark.parametrize(("events", "kw", "reason"), [
    ([INIT], {}, "no result (exit 0)"),
    ([INIT, "not json\n", "[1]\n"], {"exit_code": 1}, "no result (exit 1)"),
    ([], {"exit_code": None, "error": "FileNotFoundError"}, "launch failed (FileNotFoundError)"),
    ([*ANSWER, result(subtype="error_during_execution", is_error=True, api_error_status=500)],
     {"exit_code": 1}, "error result (error_during_execution, status 500)"),
    ([*ANSWER, {**result(), "is_error": None}], {}, "error result (success, status None)"),
    ([*ANSWER, result(subtype="error_max_turns")], {},
     "error result (error_max_turns, status None)"),
    ([*ANSWER, result(), result(subtype="x", is_error=True)], {}, "error result (x, status None)"),
    ([*ANSWER, result()], {"exit_code": 2}, "exit 2 after a success result"),
    ([*ANSWER, result()], {"exit_code": None}, "exit None after a success result"),
    ([INIT, say("t:Not logged in", model=probe.SYNTHETIC), result(keys=())], {}, OWN),
    ([INIT, result(), *reply("t:4")], {}, NONE),
    ([INIT, delta("max_tokens"), result()], {}, NONE),  # a stop with no reply started
    ([*ANSWER, delta("end_turn")], {"exit_code": 1}, "no result (exit 1)"),
    ([*ANSWER, *reply("t:4", mid="M2"), result()], {}, MORE),
    ([*ANSWER, REASK, *reply("t:4", mid="M2"), result()], {}, MORE),
    ([*ANSWER, REASK, result()], {}, MORE),
    ([INIT, start(), *reply("t:4", mid="M2"), result()], {}, MORE),
    ([*ANSWER, delta("pause_turn"), result()], {}, "a stop the table does not name (pause_turn)"),
    ([*ANSWER, REASK, *reply("t:x", mid="M2"), marker(api_error_params={"cut": "output_limit"}),
      result(is_error=True)], {}, MORE),  # the cut is M2's, not the first reply's
    ([*ANSWER, marker("server_error"), result(is_error=True)], {}, OWN),
    ([*ANSWER, marker(api_error_status=400), result(is_error=True)], {}, OWN),  # not a cut
    ([*ANSWER, marker(api_error_params={"cut": "x"}), result(is_error=True)], {}, OWN),
    ([*ANSWER, say("t:4", is_api_error_message=True), result()], {}, OWN),
    ([*ANSWER, say("t:4", error="server_error"), result()], {}, OWN),
    ([INIT, say("t:4"), result()], {}, "a reply without its stream start"),
    ([*ANSWER, say("t:x", mid="M2"), result()], {}, "a reply without its stream start"),
    ([INIT, *reply("t:4", stop="pause_turn"), marker(api_error_params={"cut": "output_limit"}),
      result(is_error=True)], {}, OWN),  # a signal never overrides a first-reply stop
    ([INIT, *reply("t:4", stop="pause_turn"), NOFALL, result()], {},
     "a stop the table does not name (pause_turn)"),
    ([INIT, start(), {"type": "assistant", "message": {"model": TIER}}, result()], {},
     "a reply without its stream start"),
])  # fmt: skip
def test_ho06_faults_by_the_table(events: list[Any], kw: dict[str, Any], reason: str) -> None:
    call = classify(events, **kw)
    assert (call.outcome, call.answer, call.reason) == ("fault", None, reason)


LIMIT = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 9}}


@pytest.mark.parametrize("events", [
    [INIT, LIMIT, result(is_error=True)],
    [INIT, result(subtype="error_during_execution", is_error=True, api_error_status=429)],
    [INIT, result(subtype="error_during_execution", api_error_status=429)],
    [INIT, start(), LIMIT],
])  # fmt: skip
def test_ho07_a_usage_limit_halts_and_a_finished_answer_survives_it(events: list[Any]) -> None:
    for kw in ({"exit_code": 1}, {"exit_code": None, "timed_out": True}):
        call = classify(events, **kw)
        assert (call.outcome, call.reason, call.halt) == ("fault", "usage limit", True)
    call = classify([*ANSWER, LIMIT, result()])
    assert (call.outcome, call.answer, call.halt, call.resets_at) == ("answer", "42", True, 9)
    bare = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}}
    odd = {"type": "rate_limit_event", "rate_limit_info": {
        "status": "rejected", "overageResetsAt": 5, "resetsAt": True}}  # fmt: skip
    assert classify([INIT, LIMIT, bare, odd], exit_code=1).resets_at == 9  # the given time stays
    assert classify([INIT, odd], exit_code=1).resets_at is None
    later = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 11}}
    assert classify([INIT, LIMIT, later], exit_code=1).resets_at == 11
    for info in ({"status": "allowed"}, {"status": "allowed_warning"}, None, "x"):
        call = classify([*ANSWER, {"type": "rate_limit_event", "rate_limit_info": info}, result()])
        assert (call.outcome, call.halt) == ("answer", False)


@pytest.mark.parametrize(("models", "keys", "h3"), [
    (("claude-haiku-5-5",), (TIER,), "other_answer"),
    ((TIER,), (TIER, "claude-haiku-5-5"), "other_key"),
    ((f"{TIER}-20260901",), (f"{TIER}-20260901",), "pin"),
    ((f"{TIER}-2026",), (TIER,), "other_answer"),
    ((TIER,), (), "pin"),
])  # fmt: skip
def test_ho08_h3_on_answering_models_then_usage_keys(
    models: tuple[str, ...], keys: tuple[str, ...], h3: str
) -> None:
    events = [INIT, start(), *(say("t:4", model=m) for m in models), result(keys=keys)]
    assert classify(events).h3 == h3
    assert classify(events, exit_code=1).h3 == h3  # read on a fault too
    timed = classify(events[:-1], exit_code=None, timed_out=True).h3  # no result, no usage keys
    assert timed == ("pin" if h3 == "other_key" else h3)


def test_ho09_the_clis_messages_and_shapes_without_a_model_or_a_list() -> None:
    call = classify([INIT, say("t:x", model=probe.SYNTHETIC), *reply("t:4"), result()])
    assert (call.h3, call.outcome, call.message_models) == (
        "pin", "fault", [probe.SYNTHETIC, TIER])  # fmt: skip
    nameless = {"type": "assistant", "message": {"id": "M1", "content": [{"type": "text"}]}}
    call = classify([INIT, start(), nameless, result()])
    assert (call.message_models, call.h3, call.answer) == (["None"], "other_answer", "")
    shapeless = {"type": "assistant", "message": {"id": "M1", "model": TIER, "content": "4"}}
    assert classify([INIT, start(), shapeless, result()]).answer == ""
    blocks = [{"type": "thinking", "text": "not the answer"}, {"type": "text", "text": "4"}, 7]
    odd = {"type": "assistant", "message": {"id": "M1", "model": TIER, "content": blocks}}
    assert classify([INIT, start(), odd, result()]).answer == "4"  # text blocks only
    first = [INIT, *reply("t:4", stop="end_turn"), delta("max_tokens"), start(), result()]
    assert (classify(first).answer, classify(first).reason) == ("4", None)  # first stop, one start
    ended = [INIT, *reply("t:4", stop="end_turn"), marker(api_error_params={"cut": "output_limit"})]
    assert classify([*ended, result()]).reason is None  # its own stop beats a marker


def test_ho10_tokens_without_a_result_and_the_last_thinking_estimate() -> None:
    events = [INIT, start(), say("thinking", usage={"input_tokens": 10, "output_tokens": 3}),
              say("t:4", usage={"input_tokens": 10, "output_tokens": 7}),
              say("t:x", model=probe.SYNTHETIC, usage={"input_tokens": 99}),
              {"type": "assistant"}]  # fmt: skip
    call = classify(events, exit_code=None, timed_out=True)
    assert (call.outcome, call.tokens) == ("fault", {"input_tokens": 10, "output_tokens": 7})
    assert classify([INIT, start()], exit_code=None, timed_out=True).tokens == {}
    think = {"type": "system", "subtype": "thinking_tokens"}
    events = [INIT, {**think, "estimated_tokens": 7}, {**think, "estimated_tokens": 31},
              {**think, "estimated_tokens": "x"}, *reply("thinking", "t:4"),
              result()]  # fmt: skip
    assert (classify(events).thinking_tokens, classify(events).answer) == (31, "4")
