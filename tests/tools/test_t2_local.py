"""Tests for tools/t2/local.py and data-manifests/t2/local-models.json, IDs C-01..C-22.

A fake llama-server (stdlib http.server in a thread) stands in for the model; no model runs
here. T2 lines 60-69 and 82; docs/t2/generator-design.md T2G-F7 (R5; Fable n-4, n-5).
"""

import http.client
import json
import threading
import time
import urllib.request
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from tools.t2 import local

REPO = Path(__file__).resolve().parents[2]
PINS = REPO / "data-manifests/t2/local-models.json"


def reply(content: str) -> dict[str, Any]:
    return {
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3},
    }


@pytest.fixture(autouse=True)
def no_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """The retry waits and the idle wait, shortened here; C-11 and C-13 pin the real values."""
    monkeypatch.setattr(local, "BACKOFF", (0.0, 0.0))
    monkeypatch.setattr(local, "IDLE_WAIT", 3.0)


@contextmanager
def fake(
    script: Sequence[tuple[int, Any, float]], gets: dict[str, Any] | None = None
) -> Iterator[tuple[str, list[dict[str, Any]]]]:
    """Serve `script` in order: (HTTP status, JSON body or raw bytes, delay in seconds); GET
    paths answer from `gets` (a body, or a list of bodies served in turn), `/slots` idle by
    default."""
    seen: list[dict[str, Any]] = []
    steps = iter(script)
    answers = {"/slots": [{"id": 0, "is_processing": False}]} | (gets or {})
    turns: dict[str, int] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = answers.get(self.path)
            if isinstance(body, tuple):
                n = turns.get(self.path, 0)
                turns[self.path] = n + 1
                body = body[min(n, len(body) - 1)]
            raw = json.dumps(body).encode()
            self.send_response(200 if body is not None else 404)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status, body, delay = next(steps)
            time.sleep(delay)
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except OSError:
                pass

        def log_message(self, *_args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", seen
    finally:
        server.shutdown()
        server.server_close()


def test_c01_an_answer_carries_text_and_token_counts() -> None:
    with fake([(200, reply("FAULT: amount R4821"), 0)]) as (url, _):
        call = local.chat(url, "system text", "user text")
    assert call.outcome == "answer"
    assert call.text == "FAULT: amount R4821"
    assert (call.prompt_tokens, call.completion_tokens, call.attempts) == (12, 3, 1)
    assert call.seconds >= 0


def test_c02_the_request_is_the_pinned_setting_for_every_model() -> None:
    with fake([(200, reply("x"), 0)]) as (url, seen):
        local.chat(url, "S", "U")
    (body,) = seen
    assert body["messages"] == [
        {"role": "system", "content": "S"},
        {"role": "user", "content": "U"},
    ]
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    for key, value in pins["settings"]["request"].items():
        assert body[key] == value
    assert body["temperature"] == 0
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert "max_tokens" not in body


def test_c03_a_live_call_that_reaches_the_time_out_is_a_timeout_not_a_fault() -> None:
    with fake([(200, reply("late"), 3)]) as (url, _):
        call = local.chat(url, "S", "U", timeout=1)
    assert call.outcome == "timeout"
    assert call.text == ""
    assert call.attempts == 1


def test_c04_faults_are_retried_twice_then_reported() -> None:
    script = [(500, {"error": "x"}, 0), (200, b"not json", 0), (200, reply("ok"), 0)]
    with fake(script) as (url, seen):
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.text, call.attempts, len(seen)) == ("answer", "ok", 3, 3)
    with fake([(503, {}, 0)] * 3) as (url, seen):
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.attempts, len(seen)) == ("fault", 3, 3)
    shapes = [b"null", b"[]", json.dumps({"choices": [{"message": "x"}]}).encode()]
    with fake([(200, body, 0) for body in shapes]) as (url, seen):  # Fable B on #60
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.attempts, len(seen)) == ("fault", 3, 3)


def test_c05_no_server_is_a_fault() -> None:
    call = local.chat("http://127.0.0.1:9", "S", "U", timeout=2)
    assert (call.outcome, call.attempts) == ("fault", 3)


def test_c06_an_empty_answer_is_an_answer_for_the_adjudicator() -> None:
    with fake([(200, reply(""), 0)]) as (url, _):
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.text) == ("answer", "")


def test_c07_the_pins_name_two_models_from_two_developers() -> None:
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    models = pins["models"]
    assert len(models) == 2
    assert len({m["developer"] for m in models}) == 2
    for m in models:
        assert len(m["sha256"]) == 64
        assert len(m["revision"]) == 40
        assert m["licence"] == "apache-2.0"
        assert m["file"].endswith(".gguf")
    assert len(pins["llama_cpp"]["commit"]) == 40
    assert pins["settings"]["timeout_seconds"] == 600
    assert pins["settings"]["fault_retries"] == 2


def test_c08_time_out_and_retries_match_the_frozen_text() -> None:
    t2 = (REPO / "prereg/T2-common-mode.md").read_text(encoding="utf-8")
    assert "The per-call time-out is 10 minutes" in t2
    assert "after 2 retries" in t2
    assert (local.TIMEOUT, local.RETRIES) == (600, 2)


def test_c09_non_text_content_and_broken_http_are_faults(monkeypatch: Any) -> None:
    """Fable's minors on #60: content that is not text, and an http.client error, are faults."""
    odd = {"choices": [{"message": {"content": 5}}], "usage": {"prompt_tokens": "1"}}
    with fake([(200, odd, 0)] * 3) as (url, seen):
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.attempts, len(seen)) == ("fault", 3, 3)
    counted = {"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": True}}
    with fake([(200, counted, 0)]) as (url, _):
        call = local.chat(url, "S", "U")
    assert (call.outcome, call.text, call.prompt_tokens) == ("answer", "ok", None)

    def broken(*_args: object, **_kwargs: object) -> object:
        raise http.client.IncompleteRead(b"")

    monkeypatch.setattr(urllib.request, "urlopen", broken)
    assert local.chat("http://127.0.0.1:9", "S", "U").outcome == "fault"


# C-10..C-17 (Fable, deep dive area 4, findings 5-8 and 15), added with the local hardening.
def test_c10_a_time_out_while_connecting_is_a_fault_not_a_model_time_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def connect_timeout(*_args: object, **_kwargs: object) -> object:
        raise urllib.error.URLError(TimeoutError("timed out"))

    monkeypatch.setattr(urllib.request, "urlopen", connect_timeout)
    call = local.chat("http://127.0.0.1:9", "S", "U")
    assert (call.outcome, call.attempts) == ("fault", 3)


def test_c11_fault_retries_wait_5_then_15_seconds_and_idle_waits_120(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    assert (local.BACKOFF, local.IDLE_WAIT) == ((5.0, 15.0), 120.0)
    slept: list[float] = []
    monkeypatch.setattr("tools.t2.local.time.sleep", slept.append)
    with fake([(503, {}, 0)] * 3) as (url, _):
        call = local.chat(url, "S", "U")
    assert (call.outcome, [s for s in slept if s]) == ("fault", [5.0, 15.0])  # the fake sleeps 0


def test_c12_the_10_minute_time_out_reaches_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[float] = []

    def record(request: object, *, timeout: float) -> object:
        if isinstance(request, urllib.request.Request):  # the model call, not the idle check
            seen.append(timeout)
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(urllib.request, "urlopen", record)
    local.chat("http://127.0.0.1:9", "S", "U")
    assert seen == [600, 600, 600]


def test_c13_a_time_out_is_returned_and_the_next_call_waits_for_the_server_to_go_idle() -> None:
    busy, idle = [{"is_processing": True}], [{"is_processing": False}]
    script = [(200, reply("late"), 2), (200, reply("ok"), 0)]
    with fake(script, {"/slots": (idle, busy, busy, idle)}) as (url, _):
        first = local.chat(url, "S", "U", timeout=1)  # idle at the start, then times out
        second = local.chat(url, "S", "U")  # busy twice: waits, then answers
    assert (first.outcome, second.outcome, second.text) == ("timeout", "answer", "ok")
    with fake([(200, reply("late"), 2)], {"/slots": (idle, busy)}) as (url, _):
        assert local.chat(url, "S", "U", timeout=1).outcome == "timeout"  # recorded first
        with pytest.raises(local.ServerError):
            local.chat(url, "S", "U")  # still busy after IDLE_WAIT: refused before the call


def test_c14_the_finish_reason_is_kept() -> None:
    cut = {"choices": [{"message": {"content": "par"}, "finish_reason": "length"}], "usage": {}}
    with fake([(200, cut, 0)]) as (url, _):
        assert local.chat(url, "S", "U").finish == "length"


def props(path: str, build: str = "b1-78febba", slots: int = 1) -> dict[str, Any]:
    return {"model_path": path, "build_info": build, "total_slots": slots}


def test_c15_the_server_must_serve_this_model_from_the_pinned_build_with_one_slot(
    tmp_path: Path,
) -> None:
    model = tmp_path / "m.gguf"
    model.write_bytes(b"w")
    for body, ok in ((props(str(model)), True), (props(str(tmp_path / "x.gguf")), False),
                     (props(str(model), "b1-1234567"), False), (props(str(model), slots=2), False),
                     (props(str(model), ""), False)):  # fmt: skip
        with fake([], {"/props": body}) as (url, _):
            if ok:
                local.check_served(url, model)
            else:
                with pytest.raises(local.ServerError):
                    local.check_served(url, model)


def test_c16_the_binary_and_its_libraries_must_match_their_pins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib  # noqa: PLC0415

    binary = tmp_path / "llama-server"
    binary.write_bytes(b"bin")
    (tmp_path / "libx.so").write_bytes(b"lib")
    good = {"llama-server": hashlib.sha256(b"bin").hexdigest(),
            "libx.so": hashlib.sha256(b"lib").hexdigest()}  # fmt: skip
    pinned = {"llama_cpp": {"host": {"sha256": good}}}
    monkeypatch.setattr(local, "pins", lambda: pinned)
    local.check_binary(binary)
    (tmp_path / "libx.so").write_bytes(b"other")
    with pytest.raises(local.ServerError):
        local.check_binary(binary)
    (tmp_path / "libx.so").unlink()
    with pytest.raises(local.ServerError):
        local.check_binary(binary)


def test_c17_the_pins_run_one_slot_without_prompt_caching() -> None:
    settings = json.loads(PINS.read_text(encoding="utf-8"))["settings"]
    args = settings["server_args"]
    assert args[args.index("-np") + 1] == "1"
    assert "--no-cache-prompt" in args
    assert settings["request"]["cache_prompt"] is False


SERVER = """#!{python}
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
args = sys.argv
port, model = int(args[args.index("--port") + 1]), args[args.index("-m") + 1]
path = {path!r} or model
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = {{"/health": {{"status": "ok"}}, "/props": {{"model_path": path,
                "build_info": "b1-78febba", "total_slots": 1}}}}.get(self.path)
        raw = json.dumps(body).encode()
        self.send_response(200 if body else 404)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def log_message(self, *a):
        pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
"""


def test_c18_serve_checks_the_served_model_and_stops_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import stat  # noqa: PLC0415
    import sys  # noqa: PLC0415

    monkeypatch.setattr(local, "check_binary", lambda _binary: None)
    model = tmp_path / "m.gguf"
    model.write_bytes(b"w")
    for name, served, ok in (("good", "", True), ("other", str(tmp_path / "x.gguf"), False)):
        binary = tmp_path / name
        binary.write_text(SERVER.format(python=sys.executable, path=served), encoding="utf-8")
        binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
        if ok:
            with local.serve(binary, model, wait=30) as url:
                assert url.startswith("http://127.0.0.1:")
                urllib.request.urlopen(f"{url}/health", timeout=5).close()  # noqa: S310
            with pytest.raises(urllib.error.URLError):  # stopped on exit
                urllib.request.urlopen(f"{url}/health", timeout=2)  # noqa: S310
        else:
            with pytest.raises(local.ServerError), local.serve(binary, model, wait=30):
                pass
    dead = tmp_path / "dead"
    dead.write_text(f"#!{sys.executable}\nraise SystemExit(1)\n", encoding="utf-8")
    dead.chmod(dead.stat().st_mode | stat.S_IEXEC)
    with pytest.raises(RuntimeError), local.serve(dead, model, wait=10):
        pass


# C-19..C-22: Fable's minors on #155 (m-1, m-2, m-4, m-5).
def test_c19_the_server_gets_no_loader_or_llama_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, str]] = []

    def popen(_args: object, **kwargs: Any) -> object:
        seen.append(kwargs["env"])
        raise RuntimeError("stop here")

    for name in ("LD_PRELOAD", "DYLD_INSERT_LIBRARIES", "LLAMA_ARG_N_GPU_LAYERS", "GGML_SCHED"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setattr(local, "check_binary", lambda _binary: None)
    monkeypatch.setattr("tools.t2.local.subprocess.Popen", popen)
    with pytest.raises(RuntimeError), local.serve(tmp_path / "bin", tmp_path / "m.gguf"):
        pass
    assert not [k for k in seen[0] if k.startswith(local.UNPINNED_ENV)]
    assert "PATH" in seen[0]


def test_c20_a_slots_read_that_times_out_is_busy_a_refused_one_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tools.t2.local.time.sleep", lambda _s: None)

    def slow(*_a: object, **_k: object) -> object:
        raise TimeoutError("read timed out")

    monkeypatch.setattr(urllib.request, "urlopen", slow)
    with pytest.raises(local.ServerError):
        local.wait_idle("http://127.0.0.1:9", wait=0.05)
    for reason in ("refused", TimeoutError("connect timed out")):

        def unreachable(*_a: object, r: object = reason, **_k: object) -> object:
            raise urllib.error.URLError(r)  # type: ignore[arg-type]

        monkeypatch.setattr(urllib.request, "urlopen", unreachable)
        local.wait_idle("http://127.0.0.1:9", wait=0.05)  # returns: the call then faults


def test_c21_seconds_leave_out_the_wait_for_the_previous_item() -> None:
    busy, idle = [{"is_processing": True}], [{"is_processing": False}]
    with fake([(200, reply("ok"), 0)], {"/slots": (busy, idle)}) as (url, _):
        call = local.chat(url, "S", "U")  # waits about 1 s for idle first
    assert (call.outcome, call.seconds < 0.9) == ("answer", True)  # the idle wait is 1 s


def test_c22_a_build_tail_shorter_than_a_short_hash_is_refused(tmp_path: Path) -> None:
    model = tmp_path / "m.gguf"
    model.write_bytes(b"w")
    with (
        fake([], {"/props": props(str(model), "b1-7")}) as (url, _),
        pytest.raises(local.ServerError),
    ):
        local.check_served(url, model)
