"""One interface for any LLM, local or hosted, in the lab harness and the helpers outside the gate
(roadmap stage 16, ADR-0038 item 2). The gate never calls it (ADR-0003), and a test enforces that.

To plug in your own LLM, write a class with one method,

    def chat(self, system: str, user: str) -> Reply: ...

that sends the system prompt and the user message once and returns a `Reply`:
- `text`: the model's answer ("" for a refusal or an error);
- `outcome`: "answer", "refusal" (the model declined) or "error" (no usable answer: a time-out,
  a fault, or another model than the one asked for);
- `model`: the model id that was asked for;
- `backend`: a short name for the route, such as "local" or "hosted";
- `settings`: the request settings that shaped the answer (temperature, effort, time-out...);
- `seconds`: the call's wall-clock time; `attempts`: how many tries it took;
- `detail`: why, when the outcome is not a plain answer (or a note such as "truncated");
- `receipt`: everything else the backend recorded, as plain JSON-able values.

A failed call (a time-out, a fault, a reply from another model) is a `Reply` with
outcome="error" and the reason in `detail`, never an exception: a caller looping over items
records it and goes on. Raise only for a setup error, where no call could be made (a server that
is not the pinned one, a CLI started inside a Claude Code session).

`LocalModel` wraps `tools.t2.local.chat` (llama.cpp `llama-server`), `HostedModel` wraps
`tools.t2.hosted.chat` (the Claude CLI), and `FakeModel` returns canned replies for tests and docs.
A live call of either real backend is a model launch: it, and any paid API use, needs Jeff's Y.
"""

import dataclasses
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

from tools.t2 import hosted, local

Outcome = Literal["answer", "refusal", "error"]


@dataclass(frozen=True)
class Reply:
    text: str
    outcome: Outcome
    model: str
    backend: str
    settings: dict[str, Any] = field(default_factory=dict)
    seconds: float = 0.0
    attempts: int = 1
    detail: str | None = None
    receipt: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Model(Protocol):
    def chat(self, system: str, user: str) -> Reply: ...


class LocalModel:
    """A model served by a running `llama-server` at `base_url` (start it with `local.serve`).
    `model` names the served model for the receipt; the request settings are the T2 pins.
    `chat` raises `local.ServerError`, a setup error, when the server stays busy before the call
    (`local.wait_idle`); a time-out or a fault of the call itself is an error `Reply`."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: float = local.TIMEOUT,
        backoff: Sequence[float] | None = None,
    ) -> None:
        self.base_url, self.model, self.timeout, self.backoff = base_url, model, timeout, backoff

    def chat(self, system: str, user: str) -> Reply:
        call = local.chat(self.base_url, system, user, timeout=self.timeout, backoff=self.backoff)
        settings = {**local.pins()["settings"]["request"], "timeout": self.timeout}
        return from_local(call, self.model, settings)


def from_local(call: local.Call, model: str, settings: Mapping[str, Any]) -> Reply:
    """An answer stays an answer (possibly empty), with detail "truncated" when the server cut
    it at the length limit (finish "length"), as the hosted backend marks a cut answer; a
    time-out or a fault is an error."""
    answered = call.outcome == "answer"
    detail = ("truncated" if call.finish == "length" else None) if answered else call.outcome
    return Reply(
        text=call.text if answered else "",
        outcome="answer" if answered else "error",
        model=model,
        backend="local",
        settings=dict(settings),
        seconds=call.seconds,
        attempts=call.attempts,
        detail=detail,
        receipt=dataclasses.asdict(call),
    )


class HostedModel:
    """A Claude tier through the Claude Code CLI. `chat` raises `hosted.InSessionError` inside a
    Claude Code session, as `hosted.chat` does. `source`, `run` and `sleep` are `hosted.chat`'s
    own seams, passed through unchanged, with its defaults. A usage limit ends the call with
    `halt` true, and `resets_at` when the CLI gave one, both kept in `receipt`; a caller looping
    over items should stop on `receipt["halt"]` rather than send the next item."""

    def __init__(  # noqa: PLR0913 - the call's settings, plus hosted.chat's seams
        self,
        tier: str,
        effort: str = "low",
        *,
        claude: str = "claude",
        timeout: float = hosted.TIMEOUT,
        source: Mapping[str, str] | None = None,
        run: hosted.Runner = hosted.launch,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.tier, self.effort, self.claude, self.timeout = tier, effort, claude, timeout
        self.source, self.run, self.sleep = source, run, sleep

    def chat(self, system: str, user: str) -> Reply:
        call = hosted.chat(self.tier, system, user, self.effort, claude=self.claude,
                           timeout=self.timeout, source=self.source, run=self.run,
                           sleep=self.sleep)  # fmt: skip
        return from_hosted(call, {"effort": self.effort, "timeout": self.timeout})


def from_hosted(call: hosted.Call, settings: Mapping[str, Any]) -> Reply:
    """The CLI's refusal (an empty answer, reason "refused") is a refusal; any other answer is an
    answer, "truncated" kept as its detail. A time-out, a fault, or an answer the tier did not
    give alone (H3 not "pin") is an error: a reply the tier did not give is never an answer."""
    outcome: Outcome
    detail = call.reason
    if call.outcome == "answer" and call.h3 == "other_answer":
        outcome, detail = "error", "another model answered (h3 other_answer)"
    elif call.outcome == "answer" and call.h3 != "pin":
        outcome, detail = "error", f"not the tier alone (h3 {call.h3})"
    elif call.outcome == "answer":
        outcome = "refusal" if call.reason == "refused" else "answer"
    else:
        outcome = "error"
    return Reply(
        text=(call.answer or "") if outcome == "answer" else "",
        outcome=outcome,
        model=call.tier,
        backend="hosted",
        settings=dict(settings),
        seconds=call.seconds,
        attempts=call.attempts,
        detail=detail,
        receipt=dataclasses.asdict(call),
    )


class FakeModel:
    """Canned replies in order, for tests and docs; no model, no network. A plain string is an
    answer. Every call is kept in `calls`; asking past the last reply raises IndexError."""

    def __init__(self, replies: Iterable[str | Reply], model: str = "fake") -> None:
        self.model = model
        self.replies = [r if isinstance(r, Reply) else self._answer(r) for r in replies]
        self.calls: list[tuple[str, str]] = []

    def _answer(self, text: str) -> Reply:
        return Reply(text=text, outcome="answer", model=self.model, backend="fake")

    def chat(self, system: str, user: str) -> Reply:
        if len(self.calls) >= len(self.replies):
            raise IndexError("FakeModel has no canned reply left")
        self.calls.append((system, user))
        return self.replies[len(self.calls) - 1]
