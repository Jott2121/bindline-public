"""T2's calls to the local models through llama.cpp's `llama-server` (T2 lines 60-69 and 76-82).

`chat` sends one item: the committed system prompt and the item's user message, with the request
settings pinned in `data-manifests/t2/local-models.json` (temperature 0, a fixed seed, thinking off,
no output cap), and returns a `Call`:
- `answer`: the model returned; `text` is its message, possibly empty, for the adjudicator;
- `timeout`: the call was live and reached line 82's 10-minute time-out. It is an error, e = 1, and
  never retried (T2G-F7, R5; Fable n-4). Each attempt first waits for `/slots` to show the
  server idle, so a generation still running after a time-out cannot make the next item or a
  retry queue behind it; if it is still busy after 120 s, `ServerError` is raised before the
  call, after the timed-out item's `Call` was already returned and recorded;
- `fault`: a connection error, an HTTP error, a malformed response or a time-out while connecting
  (before the model could respond), after 2 retries with waits between them (line 60).
`finish` is the server's finish reason, so a truncated answer is visible in the receipt.

The request is not streamed, so the server sends nothing until the answer is complete, and the
socket time-out bounds the whole call. `serve` checks the pinned `llama-server` binary and its
libraries against their pinned SHA-256s, starts it on a free port for one model, confirms through
`/props` that this process serves that model file from the pinned build with one slot, and stops
it afterwards (Fable, deep dive area 4, findings 5-8 and 15). The model files and the binary live
outside the repository.
"""

import hashlib
import http.client
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

PINS = Path(__file__).resolve().parents[2] / "data-manifests" / "t2" / "local-models.json"
TIMEOUT = 600  # seconds, T2 line 82
RETRIES = 2  # T2 line 60
BACKOFF = (5.0, 15.0)  # seconds before the first and the second retry (Fable, area 4, finding 15)
IDLE_WAIT = 120.0  # seconds a timed-out generation may take to stop
# The loader's and llama-server's own variables: none may change the pinned binary or settings.
UNPINNED_ENV = ("LD_", "DYLD_", "LLAMA_", "GGML_", "OMP_", "GOMP_")


class ServerError(RuntimeError):
    """The server is not the pinned one for this model, or it did not stop a timed-out call."""


@dataclass(frozen=True)
class Call:
    outcome: Literal["answer", "timeout", "fault"]
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None
    seconds: float  # every attempt, retry backoff included; not the wait for the last item
    attempts: int
    finish: str | None = None


def pins() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(PINS.read_text(encoding="utf-8"))
    return loaded


def chat(
    base_url: str,
    system: str,
    user: str,
    *,
    timeout: float = TIMEOUT,
    backoff: Sequence[float] | None = None,
) -> Call:
    """One call, retried only on faults; see the module docstring."""
    waits = BACKOFF if backoff is None else backoff
    body = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        **pins()["settings"]["request"],
    }
    request = urllib.request.Request(  # noqa: S310 - a local llama-server URL built by the caller
        f"{base_url}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    idle = 0.0  # time spent waiting for the previous item's generation: not this call's
    for attempt in range(1, RETRIES + 2):
        if attempt > 1:
            time.sleep(waits[attempt - 2])
        waited = time.monotonic()
        wait_idle(base_url)
        idle += time.monotonic() - waited
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
                data = json.loads(response.read())
            usage = data.get("usage") or {}
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
            if not isinstance(text, str):
                raise TypeError("content is not text")  # a malformed answer is a fault
            finish = choice.get("finish_reason")
            return Call(
                "answer",
                text,
                _count(usage.get("prompt_tokens")),
                _count(usage.get("completion_tokens")),
                time.monotonic() - start - idle,
                attempt,
                finish if isinstance(finish, str) else None,
            )
        except TimeoutError:  # the request was sent and the model was responding (line 64)
            return Call("timeout", "", None, None, time.monotonic() - start - idle, attempt)
        except urllib.error.URLError:
            pass  # includes a time-out while connecting: no model output yet, a fault (line 60)
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError,
                http.client.HTTPException):  # fmt: skip
            pass  # a malformed or wrong-shaped response is a fault, retried (T2 line 60)
    return Call("fault", "", None, None, time.monotonic() - start - idle, RETRIES + 1)


def wait_idle(base_url: str, *, wait: float | None = None) -> None:
    """Return once no slot is processing, or at once if `/slots` cannot be reached or is not
    served (the call then meets the fault path); a `/slots` read that times out after
    connecting counts as busy.
    Raise ServerError if the server is still busy after `wait`."""
    deadline = time.monotonic() + (IDLE_WAIT if wait is None else wait)
    while True:
        try:
            with urllib.request.urlopen(f"{base_url}/slots", timeout=5) as response:  # noqa: S310
                slots = json.loads(response.read())
            if not any(slot.get("is_processing") for slot in slots):
                return
        except TimeoutError:  # connected, then no answer in time: busy (Fable on #155, m-2)
            pass  # (a connect time-out arrives as URLError and returns: the call then faults)
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
            return
        if time.monotonic() >= deadline:
            raise ServerError("the server stayed busy (a stuck generation, or no /slots answer)")
        time.sleep(1)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 24), b""):
            digest.update(block)
    return digest.hexdigest()


def check_binary(binary: Path) -> None:
    """The binary and each pinned library beside it match their pinned SHA-256s."""
    pinned: dict[str, str] = pins()["llama_cpp"]["host"]["sha256"]
    for name, digest in pinned.items():
        path = binary if name == binary.name else binary.parent / name
        if not path.is_file() or sha256(path) != digest:
            raise ServerError(f"{name} does not match its pin")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def check_served(url: str, model: Path) -> None:
    """`/props` names this model file, the pinned build and one slot."""
    with urllib.request.urlopen(f"{url}/props", timeout=10) as response:  # noqa: S310
        props = json.loads(response.read())
    build = str(props.get("build_info", "")).rsplit("-", 1)[-1]
    served = Path(str(props.get("model_path", ""))).resolve()
    if served != model.resolve():
        raise ServerError("the server is serving a different model file")
    if len(build) < 7 or not str(pins()["llama_cpp"]["commit"]).startswith(build):  # noqa: PLR2004 - git's short hash
        raise ServerError("the server is not the pinned build")
    if props.get("total_slots") != 1:
        raise ServerError("the server does not run exactly one slot")


def _count(value: object) -> int | None:
    """A token count as the server reported it, or None if it is not a whole number."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


@contextmanager
def serve(
    binary: Path, model: Path, port: int | None = None, *, wait: float = 180
) -> Iterator[str]:
    """Run the pinned `llama-server` for `model` on a free localhost port; yield its base URL."""
    check_binary(binary)
    port = free_port() if port is None else port
    args = [str(binary), "-m", str(model), "--port", str(port), *pins()["settings"]["server_args"]]
    env = {k: v for k, v in os.environ.items() if not k.startswith(UNPINNED_ENV)}
    proc = subprocess.Popen(  # noqa: S603 - the pinned binary, arguments built here
        args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError("llama-server exited before it became healthy")
            try:
                with urllib.request.urlopen(f"{url}/health", timeout=2) as response:  # noqa: S310
                    if response.status == 200:  # noqa: PLR2004 - HTTP OK
                        break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError("llama-server did not become healthy")
        if proc.poll() is not None:  # a stale server on the port answered, and ours died
            raise ServerError("llama-server exited after the health check")
        check_served(url, model)
        if proc.poll() is not None:
            raise ServerError("llama-server exited while it was being checked")
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
