# Adapter guide

This guide is for helper code outside the gate. The adapter is an interface your own code calls: nothing in the lab harness takes a `Model` yet. It does not apply to `bindline check`, which never calls a model.

The adapter is `tools/models/__init__.py`. It lives in `tools/`, not in the installed wheel (ADR-0038, item 2).

## The protocol

A model is any class with one method:

```python
def chat(self, system: str, user: str) -> Reply: ...
```

It sends the system prompt and the user message once and returns a `Reply`. `Model` is a runtime-checkable `Protocol`, so you do not subclass it.

## The Reply

`Reply` is a frozen dataclass. Its fields:

| Field | Meaning |
|---|---|
| `text` | The model's answer. Empty for a refusal or an error. |
| `outcome` | `"answer"`, `"refusal"` (the model declined) or `"error"` (no usable answer: a time-out, a fault, or another model than the one asked for). |
| `model` | The model id that was asked for. |
| `backend` | A short name for the route, such as `"local"` or `"hosted"`. |
| `settings` | The request settings that shaped the answer: temperature, effort, time-out and so on. |
| `seconds` | The call's wall-clock time. |
| `attempts` | How many tries it took. |
| `detail` | Why, when the outcome is not a plain answer, or a note such as `"truncated"`. |
| `receipt` | Everything else the backend recorded, as plain JSON-able values. |

`seconds` and `attempts` default to 0.0 and 1. `detail` defaults to `None`. `settings` and `receipt` default to empty dicts.

## Write your own model

```python
from tools.models import Reply


class MyModel:
    def chat(self, system: str, user: str) -> Reply:
        answer = my_client.complete(system, user)  # your call
        return Reply(text=answer, outcome="answer", model="my-model", backend="mine")
```

Return `outcome="error"` with an empty `text` when the call fails, and put the reason in `detail`. A reply the model did not give is never an answer.

## FakeModel, for tests

`FakeModel` returns canned replies in order. It makes no model call and no network call.

```python
from tools.models import FakeModel

model = FakeModel(["first answer", "second answer"])
reply = model.chat("system prompt", "user message")
assert reply.text == "first answer" and reply.backend == "fake"
assert model.calls == [("system prompt", "user message")]
```

A plain string is an answer. A `Reply` is returned as it is, so you can plant a refusal or an error. Every call is kept in `calls`. Asking past the last reply raises `IndexError`. Use it in tests and in docs.

## LocalModel and HostedModel

Both wrap the lab harness's own backends, which exist already:

- `LocalModel(base_url, model)` wraps `tools.t2.local.chat`, which talks to a running llama.cpp `llama-server`. Start the server with `local.serve`. The request settings are the T2 pins.
- `HostedModel(tier, effort="low")` wraps `tools.t2.hosted.chat`, which runs a Claude tier through the Claude Code CLI. Its `chat` raises `hosted.InSessionError` when called inside a Claude Code session, as `hosted.chat` does. An answer from another model than the tier is an error. The CLI's refusal is a `"refusal"`.

## The gate never calls a model

The gate path is deterministic code over plain files. It uses no trained or hosted model, no learned threshold and no network call (ADR-0003). A learned or LLM-assisted helper may exist only outside the gate.

A test enforces this: `tests/unit/test_adr0003_gate_imports.py`. It reads every module under `src/bindline/gate/` and `src/bindline/cards/`, and every `bindline` module they import, and allows only an allowlist of standard-library modules, pydantic and `bindline`. It names `tools` (the adapter and its backends), the network modules and the ML libraries as denied. A change that imports the adapter from the gate fails that test.

## A live call is a model launch, and your cost

A call to `LocalModel` or `HostedModel` is a live model call. It uses your machine or your account, and any paid API use is your cost. In this repository a live call is a model launch that needs the project owner's approval (ADR-0038, item 2). If you run your own copy, the same applies to your own limits and budget.

Write tests with `FakeModel`. Do not put a live backend in a test.
