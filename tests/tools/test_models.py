"""Tests for tools/models (the model adapter, ADR-0038 item 2), IDs MA-01..MA-08.

The real `local.chat` and `hosted.chat` run, with their network and process seams replaced:
`urlopen` and the idle wait for the local server, the `run` seam for the CLI. Sockets and
subprocesses are refused for the whole module, so no server starts and no model is called.
"""

import json
import socket
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

import pytest
from tools.models import FakeModel, HostedModel, LocalModel, Model, Reply
from tools.t2 import hosted, local

TIER = "claude-sonnet-5-5"
REQUEST = {"temperature": 0, "seed": 4242}


@pytest.fixture(autouse=True)
def no_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    """No socket, no subprocess, no pinned-settings file: a slip fails the test."""

    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("a test of tools/models tried to reach a model")

    for owner, name in ((socket, "socket"), (socket, "create_connection"),
                        (subprocess, "Popen"), (urllib.request, "urlopen")):  # fmt: skip
        monkeypatch.setattr(owner, name, refused)
    monkeypatch.setattr(local, "pins", lambda: {"settings": {"request": REQUEST}})
    monkeypatch.setattr(local, "wait_idle", lambda *_a, **_k: None)


class Response:
    def __init__(self, body: dict[str, Any]) -> None:
        self.body = json.dumps(body).encode()

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *_args: object) -> None:
        pass

    def read(self) -> bytes:
        return self.body


def serve(monkeypatch: pytest.MonkeyPatch, answer: object) -> list[dict[str, Any]]:
    """`urlopen` answers with `answer` (a JSON body, or an exception to raise) every time."""
    sent: list[dict[str, Any]] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> Response:
        assert isinstance(request.data, bytes)
        sent.append({**json.loads(request.data), "timeout": timeout})
        if isinstance(answer, BaseException):
            raise answer
        assert isinstance(answer, dict)
        return Response(answer)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return sent


def test_ma01_every_backend_satisfies_the_protocol_and_the_fake_is_deterministic() -> None:
    refusal = Reply(text="", outcome="refusal", model="fake", backend="fake", detail="refused")
    fake = FakeModel(["42", refusal])
    for model in (fake, LocalModel("http://127.0.0.1:1", "m"), HostedModel(TIER)):
        assert isinstance(model, Model)
    first, second = fake.chat("S", "u1"), fake.chat("S", "u2")
    assert (first.text, first.outcome, first.model) == ("42", "answer", "fake")
    assert second is refusal
    assert fake.calls == [("S", "u1"), ("S", "u2")]
    with pytest.raises(IndexError):
        fake.chat("S", "u3")
    assert fake.calls == [("S", "u1"), ("S", "u2")]  # a refused ask is not recorded
    assert FakeModel(["a", "b"]).chat("S", "u") == FakeModel(["a", "c"]).chat("S", "u")


def test_ma02_a_local_answer_keeps_its_text_settings_and_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = {"choices": [{"message": {"content": "42"}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3}}  # fmt: skip
    sent = serve(monkeypatch, body)
    reply = LocalModel("http://x", "qwen", timeout=30, backoff=(0.0, 0.0)).chat("sys", "user")
    assert sent == [{"messages": [{"role": "system", "content": "sys"},
                                  {"role": "user", "content": "user"}], **REQUEST,
                     "timeout": 30}]  # fmt: skip
    assert (reply.text, reply.outcome, reply.detail) == ("42", "answer", "truncated")
    assert (reply.model, reply.backend, reply.attempts) == ("qwen", "local", 1)
    assert reply.settings == {**REQUEST, "timeout": 30}
    assert reply.seconds == reply.receipt["seconds"] >= 0
    kept = {"outcome": "answer", "prompt_tokens": 12, "completion_tokens": 3, "finish": "length",
            "attempts": 1}  # fmt: skip
    assert {k: reply.receipt[k] for k in kept} == kept
    empty = {"choices": [{"message": {"content": ""}}]}
    serve(monkeypatch, empty)
    reply = LocalModel("http://x", "qwen").chat("S", "U")
    assert (reply.text, reply.outcome) == ("", "answer")  # empty is an answer, for adjudication
    assert reply.detail is None  # no finish reason: not marked truncated


@pytest.mark.parametrize(("error", "detail", "attempts"), [
    (TimeoutError("timed out"), "timeout", 1),  # the model was answering: never retried
    (urllib.error.URLError("refused"), "fault", 3),  # no model output: retried twice
])  # fmt: skip
def test_ma03_a_local_timeout_or_fault_is_an_error(
    monkeypatch: pytest.MonkeyPatch, error: Exception, detail: str, attempts: int
) -> None:
    serve(monkeypatch, error)
    reply = LocalModel("http://x", "qwen", backoff=(0.0, 0.0)).chat("S", "U")
    assert (reply.text, reply.outcome, reply.detail) == ("", "error", detail)
    assert (reply.attempts, reply.receipt["outcome"], reply.receipt["attempts"]) == (
        attempts, detail, attempts)  # fmt: skip


START = {"type": "stream_event", "event": {"type": "message_start", "message": {"id": "M1"}}}


def text(model: str = TIER) -> dict[str, Any]:
    content = [{"type": "text", "text": "42"}]
    return {"type": "assistant", "message": {"id": "M1", "model": model, "content": content}}


def stop(reason: str) -> dict[str, Any]:
    delta = {"type": "message_delta", "delta": {"stop_reason": reason}}
    return {"type": "stream_event", "event": delta}


def result(key: str = TIER) -> dict[str, Any]:
    return {"type": "result", "subtype": "success", "is_error": False, "result": "42",
            "usage": {"input_tokens": 2, "output_tokens": 1}, "modelUsage": {key: {}}}  # fmt: skip


Runner = Callable[[list[str], str, Mapping[str, str], float], hosted.Raw]


Seen = list[tuple[list[str], str, float]]


def cli(*runs: hosted.Raw) -> tuple[Runner, Seen]:
    """A stand-in for `hosted.launch`: it returns `runs` in turn and keeps what it was sent
    (the argv, the item on stdin and the time-out)."""
    seen: Seen = []

    def run(argv: list[str], user: str, _env: Mapping[str, str], timeout: float) -> hosted.Raw:
        seen.append((argv, user, timeout))
        return runs[min(len(seen), len(runs)) - 1]

    return run, seen


def raw(*events: dict[str, Any], timed_out: bool = False, code: int | None = 0) -> hosted.Raw:
    return hosted.Raw([json.dumps(e) for e in events], timed_out, code, 2.5)


def hosted_reply(*runs: hosted.Raw, pauses: list[float] | None = None) -> tuple[Reply, Seen]:
    run, seen = cli(*runs)
    slept = [] if pauses is None else pauses
    model = HostedModel(TIER, "medium", claude="/opt/cli/claude", timeout=60, source={}, run=run,
                        sleep=slept.append)  # fmt: skip
    return model.chat("the system", "the item"), seen


def test_ma04_a_hosted_answer_keeps_its_text_settings_and_receipt() -> None:
    reply, seen = hosted_reply(raw(START, text(), stop("end_turn"), result()))
    argv, user, timeout = seen[0]
    assert (user, timeout, argv[0]) == ("the item", 60, "/opt/cli/claude")
    assert argv[argv.index("--system-prompt") + 1] == "the system"
    assert argv[argv.index("--model") + 1] == TIER
    assert argv[argv.index("--effort") + 1] == "medium"
    assert (reply.text, reply.outcome, reply.detail) == ("42", "answer", None)
    assert (reply.model, reply.backend, reply.attempts, reply.seconds) == (TIER, "hosted", 1, 2.5)
    assert reply.settings == {"effort": "medium", "timeout": 60}
    assert {k: reply.receipt[k] for k in ("tier", "h3", "halt", "tokens", "message_models")} == {
        "tier": TIER, "h3": "pin", "halt": False, "message_models": [TIER],
        "tokens": {"input_tokens": 2, "output_tokens": 1}}  # fmt: skip


@pytest.mark.parametrize(("events", "outcome", "text_", "detail"), [
    ((START, stop("refusal"), result()), "refusal", "", "refused"),
    ((START, text(), stop("max_tokens"), result()), "answer", "42", "truncated"),
    ((START, text("claude-other-1"), stop("end_turn"), result("claude-other-1")), "error", "",
     "another model answered (h3 other_answer)"),
    ((START, text(), stop("end_turn"), result("claude-other-1")), "error", "",
     "not the tier alone (h3 other_key)"),
])  # fmt: skip
def test_ma05_a_refusal_a_cut_and_another_models_answer(
    events: tuple[dict[str, Any], ...], outcome: str, text_: str, detail: str
) -> None:
    reply, _ = hosted_reply(raw(*events))
    assert (reply.outcome, reply.text, reply.detail, reply.attempts) == (outcome, text_, detail, 1)
    assert reply.receipt["outcome"] == "answer"  # the backend's own outcome stays in the receipt


def test_ma06_a_hosted_timeout_or_fault_is_an_error_with_its_reason() -> None:
    reply, seen = hosted_reply(raw(START, text(), timed_out=True, code=None))
    assert (reply.outcome, reply.text, reply.attempts, len(seen)) == ("error", "", 1, 1)
    assert reply.detail == "time-out after the first model output"
    reply, seen = hosted_reply(raw(code=1))
    assert (reply.outcome, reply.text, reply.attempts, len(seen)) == ("error", "", 3, 3)
    assert reply.detail == "no result (exit 1)"
    assert reply.receipt["faults"] == ["no result (exit 1)"] * 3


def test_ma07_a_fault_then_an_answer_is_an_answer_after_three_attempts() -> None:
    pauses: list[float] = []
    reply, seen = hosted_reply(raw(code=1), raw(code=1), raw(START, text(), stop("end_turn"),
                                                             result()), pauses=pauses)  # fmt: skip
    assert (reply.outcome, reply.text, reply.attempts, len(seen)) == ("answer", "42", 3, 3)
    assert pauses == list(hosted.PAUSES)  # the model's sleep seam is the one hosted.chat uses


def test_ma08_the_hosted_model_refuses_inside_a_claude_code_session() -> None:
    run, seen = cli(raw(START, text(), stop("end_turn"), result()))
    model = HostedModel(TIER, source={"CLAUDECODE": "1"}, run=run)
    with pytest.raises(hosted.InSessionError):
        model.chat("S", "U")
    assert seen == []
