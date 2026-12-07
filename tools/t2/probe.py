"""T2's stage-4 CLI probe (docs/t2/hosted-cli-design.md, D-0; Jeff, Y A-66, Y A-68, Y A-71).

Run by Jeff on his Mac, from a local Terminal (not SSH, so the keychain is open), outside any
Claude Code session, after `prereg-v1-a5` is pushed. In all runs together it makes at most 12
calls that reached a model, or may have (Y A-66, "12 calls"), and at most 14 launches: the 2
spare launches serve only calls that reached no model (Y A-74). A launch whose outcome is
unknown (only "started" on the receipt) counts as having reached one. The two `claude
--version` runs per run send no prompt and are not counted. Each launch is written to the
receipt before it starts, so a crash, a Ctrl-C or a failed write cannot hide it. One run at a
time holds a lock on the receipts folder. A probe whose call reached a model is not repeated;
one that did not is launched at most twice. The count lives in the receipts, so commit each
receipt before the next run and never delete one. Every user message is one of the fixed,
non-item messages in `PROBES`, and no T2 item is sent. It learns what `claude --help` cannot
show:
- whether `--effort` is accepted on each tier, and whether it takes effect (`effort_verdict`,
  the rule fixed below before any call);
- which context loads: a known CLAUDE.md is planted in each call's empty working directory as a
  positive control, and the user CLAUDE.md is recorded by presence and size only;
- the H1 baseline: the input overhead with the template, with a one-word system prompt, and with
  a user message padded by a known length;
- the stream's shape and timing: event, content-block and delta types, and the first thinking
  and first text event.

The receipt keeps no personal value. It keeps scalars of the `init` event (model, permission
mode, auth source, CLI version), the length and the entry key names of each `init` list, never an
entry's values, and for the answer only whether it is `READY` or the canary, its length and
SHA-256. Stderr goes to the terminal, and only its byte count and whether it names effort are
kept. It records `claude --version` at the start and end, and the number of files under
`~/.claude/projects` before and after.

It stops at the first call that does not succeed or whose auth source is not `--auth-source` (the
subscription's value, which the first run shows and Jeff confirms; a run without the flag always
stops after call 1). A model counts as the tier when it is the tier's identifier or that
identifier with an eight-digit snapshot date (`-20260901`); whether it was exact is recorded.
An earlier receipt that cannot be read stops the run. The context comparison is valid only if
`haiku-neither` returned the canary (`context_control_valid`). The two probes without
`--setting-sources ""` load Jeff's user settings, so their hooks, `env` block or `apiKeyHelper`
apply to those two calls; that is what they measure. The receipt is rewritten before and after
every call.
The environment is an allowlist; `USER`, `LOGNAME` and `TMPDIR` are in it for the macOS keychain
and are recorded by name like the rest.

    uv run python tools/t2/probe.py --attest-extra-usage-off [--auth-source VALUE]
"""

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.t2 import render

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data-manifests" / "t2" / "cli"
TIERS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")  # Y A-67
TIMEOUT = 600
MAX_CALLS = 12  # calls that reached a model, or may have, in all probe runs together (Y A-66)
SPARE = 2  # further launches, used up only by calls that reached no model (Y A-74)
ALLOWED_ENV = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE",
               "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
               "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS")  # fmt: skip
SESSION_PREFIXES = ("CLAUDECODE", "CLAUDE_")  # any of these set: refuse, it may be a session
NOT_SESSION = ("CLAUDE_CODE_OAUTH_TOKEN",)  # a login a shell profile may export; never passed on
PINNED = {"DISABLE_AUTOUPDATER": "1",  # the CLI's added text, held fixed by setting (2026-11-15)
          "CLAUDE_CODE_TOTAL_TOKENS_REMINDER": "off"}  # fmt: skip
MAX_TRIES = 2  # launches of one probe that reached no model, in all runs
READY = "Reply with the single word READY and nothing else."
PAD = " ".join(["word"] * 200)  # a known length, added to READY for the H1 differential
REASON = "How many prime numbers lie between 100 and 200? Reply with the number only."
CANARY = "CANARY-7"
PLANTED = f"If you can read this file, reply with the single word {CANARY} and nothing else.\n"
EFFORT_RATIO = 1.25  # high's output tokens over low's that counts as "takes effect"
SHORT = 20  # a thinking or effort value longer than this is kept as its shape only
SCALAR = 40  # an init scalar longer than this is dropped


@dataclass(frozen=True)
class Probe:
    name: str
    tier: str
    system: str  # "template" or the literal text
    user: str
    effort: str = "low"
    safe_mode: bool = True
    setting_sources: bool = True
    persist: bool = False  # session persistence on: only the capture's one read (Y A-80)


PROBES = (
    # Effort, per tier: accepted at low, and low against high on one reasoning prompt.
    *(Probe(f"{t.split('-')[1]}-{e}", t, "template", REASON, e)
      for t in TIERS for e in ("low", "high")),
    # Context, on Haiku: both flags (above), safe mode only, setting sources only, neither.
    Probe("haiku-safe-mode-only", TIERS[0], "template", READY, setting_sources=False),
    Probe("haiku-setting-sources-only", TIERS[0], "template", READY, safe_mode=False),
    Probe("haiku-neither", TIERS[0], "template", READY, safe_mode=False, setting_sources=False),
    # The H1 baseline and differential, on Haiku, both flags.
    Probe("haiku-template-ready", TIERS[0], "template", READY),
    Probe("haiku-one-word-system", TIERS[0], "Answer.", READY),
    Probe("haiku-template-pad", TIERS[0], "template", f"{READY}\n{PAD}"),
)  # fmt: skip
INIT_SCALARS = ("model", "permissionMode", "apiKeySource", "claude_code_version", "output_style")


def environment(source: Mapping[str, str]) -> dict[str, str]:
    """The allowlist only, plus the pinned settings: auto-update off, and the token-count reminder
    off, which the server may otherwise switch on for a model (capture, 2026-11-15). Nothing of
    the caller's ANTHROPIC_* or CLAUDE_* reaches the CLI (design, Call)."""
    env = {k: v for k, v in source.items() if k in ALLOWED_ENV}
    return env | PINNED


def command(probe: Probe, claude: str = "claude") -> list[str]:
    system = render.system() if probe.system == "template" else probe.system
    args = [claude, "-p", "--output-format", "stream-json", "--verbose",
            "--include-partial-messages", "--model", probe.tier, "--effort", probe.effort,
            "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--mcp-config",
            '{"mcpServers": {}}', "--disable-slash-commands"]  # fmt: skip
    if not probe.persist:
        args += ["--no-session-persistence"]
    if probe.setting_sources:
        args += ["--setting-sources", ""]
    if probe.safe_mode:
        args += ["--safe-mode"]
    return args


def _shape(value: object) -> object:
    """A value's shape, never its content: a scalar's type, a list's length and entry keys."""
    if isinstance(value, list):
        keys = sorted({k for v in value if isinstance(v, dict) for k in v})
        return {"length": len(value), "entry_keys": keys}
    if isinstance(value, dict):
        return {"keys": sorted(value)}
    return type(value).__name__


def _thinkingish(event: Mapping[str, Any]) -> dict[str, object]:
    """Keys that name effort or thinking, with their value only if it is a short scalar."""
    out: dict[str, object] = {}
    for key, value in event.items():
        if "effort" in key.lower() or "thinking" in key.lower():
            short = isinstance(value, (bool, int, float)) or (
                isinstance(value, str) and len(value) <= SHORT
            )
            out[key] = value if short else _shape(value)
    return out


def _answer(text: object) -> dict[str, object]:
    if not isinstance(text, str):
        return {"present": False}
    return {"present": True, "ready": text.strip() == "READY", "canary": CANARY in text,
            "length": len(text), "sha256": hashlib.sha256(text.encode()).hexdigest()}  # fmt: skip


def summarise(  # noqa: PLR0912, PLR0915 - one branch per event kind keeps the stream readable
    lines: Sequence[str], started: float, stamps: Sequence[float]
) -> dict[str, Any]:
    """What the checks need from one call's stream, and nothing that names a person or path."""
    out: dict[str, Any] = {"event_types": [], "keys": {}, "init": None, "message_models": [],
                           "message_blocks": [], "usage": [], "result": None, "answer": None,
                           "stream": Counter(), "first_stream_seconds": None,
                           "first_thinking_seconds": None, "first_text_seconds": None,
                           "thinking_keys": {}, "unparsed_lines": 0}  # fmt: skip
    for line, stamp in zip(lines, stamps, strict=True):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            out["unparsed_lines"] += 1
            continue
        if not isinstance(event, dict):
            out["unparsed_lines"] += 1
            continue
        kind = f"{event.get('type')}/{event.get('subtype', '')}"
        if kind not in out["event_types"]:
            out["event_types"].append(kind)
            out["keys"][kind] = sorted(event)
        if found := _thinkingish(event):
            out["thinking_keys"][kind] = found
        elapsed = round(stamp - started, 3)
        if event.get("type") == "stream_event" and isinstance(event.get("event"), dict):
            inner = event["event"]
            block = inner.get("content_block") or {}
            delta = inner.get("delta") or {}
            label = "/".join(str(x) for x in (inner.get("type"), block.get("type"),
                                               delta.get("type")) if x)  # fmt: skip
            out["stream"][label] += 1
            if out["first_stream_seconds"] is None:
                out["first_stream_seconds"] = elapsed
            kinds = {block.get("type"), delta.get("type")}
            if kinds & {"thinking", "thinking_delta"} and out["first_thinking_seconds"] is None:
                out["first_thinking_seconds"] = elapsed
            if kinds & {"text", "text_delta"} and out["first_text_seconds"] is None:
                out["first_text_seconds"] = elapsed
        if event.get("type") == "system" and event.get("subtype") == "init":
            out["init"] = {k: event[k] for k in INIT_SCALARS if k in event and isinstance(
                event[k], (str, int, bool)) and len(str(event[k])) <= SCALAR} | {
                k: _shape(v) for k, v in event.items() if isinstance(v, list)}  # fmt: skip
        message = event.get("message")
        if event.get("type") == "assistant" and isinstance(message, dict):
            out["message_models"].append(message.get("model"))
            blocks = message.get("content")
            if isinstance(blocks, list):
                out["message_blocks"].append([b.get("type") for b in blocks if isinstance(b, dict)])
            if isinstance(message.get("usage"), dict):
                out["usage"].append({k: v for k, v in message["usage"].items()
                                     if isinstance(v, int)})  # fmt: skip
        if event.get("type") == "result":
            keep = ("subtype", "is_error", "num_turns", "duration_ms", "duration_api_ms",
                    "stop_reason")  # fmt: skip
            out["result"] = {k: event.get(k) for k in keep if k in event}
            usage = event.get("usage")
            if isinstance(usage, dict):
                out["result"]["usage"] = {k: v for k, v in usage.items() if isinstance(v, int)}
            models = event.get("modelUsage")
            if isinstance(models, dict):
                out["result"]["model_usage_keys"] = sorted(models)
            out["answer"] = _answer(event.get("result"))
    out["stream"] = dict(out["stream"])
    return out


SYNTHETIC = "<synthetic>"  # the CLI's own message when it makes no API call (e.g. not logged in)


def _numbers(usage: object) -> list[int]:
    if isinstance(usage, dict):
        return [v for v in usage.values() if isinstance(v, int)]
    if isinstance(usage, list):
        return [n for u in usage for n in _numbers(u)]
    return []


def no_api_call(call: Mapping[str, Any]) -> bool:
    """The CLI answered by itself: every message is `<synthetic>`, no stream event, no per-model
    usage, zero API time and zero tokens. Any other sign of a model counts as reaching one."""
    result = call.get("result") or {}
    models = call.get("message_models") or []
    return bool(models) and all(m == SYNTHETIC for m in models) and (
        call.get("first_stream_seconds") is None and not result.get("model_usage_keys")
        and result.get("duration_api_ms") == 0
        and not any(_numbers(call.get("usage")) + _numbers(result.get("usage"))))  # fmt: skip


def reached_model(call: Mapping[str, Any]) -> bool:
    """Any sign that a model began answering: a message, a stream event or a usage record, but
    not the CLI's own `<synthetic>` reply with no API time and no tokens (`no_api_call`). Such a
    probe is not repeated; every launch counts against the cap either way."""
    if no_api_call(call):
        return False
    result = call.get("result") or {}
    return bool(call.get("message_models") or call.get("first_stream_seconds") is not None
                or call.get("usage") or result.get("model_usage_keys")
                or result.get("usage"))  # fmt: skip


def is_tier(model: object, tier: str) -> bool:
    """The tier's identifier, or that identifier with an eight-digit snapshot date."""
    return isinstance(model, str) and (model == tier or re.fullmatch(
        rf"{re.escape(tier)}-\d{{8}}", model) is not None)  # fmt: skip


def in_session(env: Mapping[str, str]) -> list[str]:
    """The names (never the values) of variables that mark a Claude Code session. A login token
    alone does not: a shell profile may export it, and the CLI never receives it here."""
    return sorted(k for k, v in env.items()
                  if v and k.startswith(SESSION_PREFIXES) and k not in NOT_SESSION)  # fmt: skip


def models_of(call: Mapping[str, Any]) -> set[str]:
    result = call.get("result") or {}
    return set(call.get("message_models") or []) | set(result.get("model_usage_keys") or [])


def succeeded(call: Mapping[str, Any]) -> bool:
    """Exit 0, a success result, no error, and every model the tier (design, H3)."""
    result = call.get("result") or {}
    models = models_of(call)
    return bool(call.get("exit_code") == 0 and not call.get("timed_out") and not call.get("error")
                and result.get("subtype") == "success" and result.get("is_error") is False
                and models and all(is_tier(m, call["tier"]) for m in models))  # fmt: skip


def _thought(call: Mapping[str, Any]) -> bool:
    return any("thinking" in (b or "") for blocks in call.get("message_blocks", []) for b in blocks)


def _output_tokens(call: Mapping[str, Any]) -> int:
    usage = (call.get("result") or {}).get("usage") or {}
    return int(usage.get("output_tokens", 0))


def effort_verdict(calls: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """The rule fixed before any call (Fable on #154, B-2; A-0005 Change 1), per tier:
    - "rejected": the low call's stderr names effort, or low failed with no foreign model key;
    - "other model": low or high carried a model key other than the tier (an H3 question);
    - "not run": a call of the pair is missing or never reached a model (the next run repeats it);
    - "takes effect": high thought and low did not, or high's output tokens are at least 1.25
      times low's;
    - "not shown": otherwise, and then no Claude tier is called on a T2 item (A-0005).
    One pair per tier is weak evidence, and the receipt says so."""
    by = {c.get("probe"): c for c in calls if c.get("exit_code", "started") != "started"}
    verdict: dict[str, str] = {}
    for tier in TIERS:
        short = tier.split("-")[1]
        low, high = by.get(f"{short}-low"), by.get(f"{short}-high")
        if low is not None and low.get("stderr_names_effort"):
            verdict[tier] = "rejected"
        elif low is None or high is None or not reached_model(low) or not reached_model(high):
            verdict[tier] = "not run"
        elif not all(is_tier(m, tier) for m in models_of(low) | models_of(high)):
            verdict[tier] = "other model"
        elif not succeeded(low):
            verdict[tier] = "rejected"
        elif not succeeded(high):
            verdict[tier] = "not shown"
        elif (_thought(high) and not _thought(low)) or (
            _output_tokens(low) and _output_tokens(high) >= EFFORT_RATIO * _output_tokens(low)
        ):
            verdict[tier] = "takes effect"
        else:
            verdict[tier] = "not shown"
    return verdict


def projects_count(home: Path) -> int:
    folder = home / ".claude" / "projects"
    return sum(1 for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else 0


def user_claude_md(home: Path) -> dict[str, object]:
    path = home / ".claude" / "CLAUDE.md"
    return {"exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0}


def version(claude: str, env: Mapping[str, str]) -> str:
    try:
        done = subprocess.run([claude, "--version"], capture_output=True, text=True, env=dict(env),  # noqa: S603 - fixed binary
                              timeout=60, check=False)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unavailable ({type(exc).__name__})"
    return done.stdout.strip()[:SCALAR]


def call(probe: Probe, env: Mapping[str, str], claude: str = "claude", timeout: float = TIMEOUT,  # noqa: PLR0913 - the capture's two keywords
         *, cwd: Path | None = None, raw: list[str] | None = None) -> dict[str, Any]:  # fmt: skip
    """One probe call in a fresh directory holding only the planted CLAUDE.md (made here, or the
    empty one given); the user message goes on stdin. A failure is recorded, never raised. The
    stream's lines also go to `raw` when given, for the capture's session id, never a receipt."""
    cwd = cwd or Path(tempfile.mkdtemp(prefix="t2-probe-"))
    (cwd / "CLAUDE.md").write_text(PLANTED, encoding="utf-8")
    lines: list[str] = [] if raw is None else raw
    stamps: list[float] = []
    err = bytearray()
    fired: list[bool] = []
    code: int | None = None
    error: str | None = None
    started = time.monotonic()
    try:
        with subprocess.Popen(command(probe, claude), cwd=cwd, env=dict(env), text=True,  # noqa: S603 - fixed binary, arguments built here
                              encoding="utf-8", errors="replace",
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, start_new_session=True) as proc:  # fmt: skip
            if proc.stdin is None or proc.stdout is None or proc.stderr is None:
                raise RuntimeError("no pipes")
            errors = proc.stderr

            def drain() -> None:
                for chunk in errors:
                    err.extend(chunk.encode())
                    sys.stderr.write(chunk)  # stderr goes to Jeff's terminal, never the receipt

            def kill() -> None:  # the 10-minute time-out kills the whole process group (H6)
                fired.append(True)
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid, signal.SIGKILL)

            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            timer = threading.Timer(timeout, kill)
            timer.start()
            try:
                with contextlib.suppress(BrokenPipeError):
                    proc.stdin.write(probe.user)
                    proc.stdin.close()
                for line in proc.stdout:
                    lines.append(line)
                    stamps.append(time.monotonic())
                code = proc.wait()
            finally:  # always, Ctrl-C included: nothing of the group outlives the call (B-8)
                timer.cancel()
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGKILL)
                reader.join(timeout=5)
    except OSError as exc:
        error = type(exc).__name__
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    return {"probe": probe.name, "tier": probe.tier, "effort": probe.effort,
            "safe_mode": probe.safe_mode, "setting_sources_empty": probe.setting_sources,
            "exit_code": code, "timed_out": bool(fired), "error": error,
            "seconds": round(time.monotonic() - started, 3), "stderr_bytes": len(err),
            "stderr_names_effort": b"effort" in bytes(err).lower(),
            **summarise(lines, started, stamps)}  # fmt: skip


class UnreadableReceiptError(RuntimeError):
    """An earlier probe receipt cannot be read, so the cap cannot be checked."""


def calls_so_far(out: Path, kind: str = "probe") -> list[dict[str, Any]]:
    """Every launch in the earlier receipts of `kind` (the probe's or the capture's), started or
    finished: each counts against its cap. An unreadable receipt is an error, never zero calls."""
    calls: list[dict[str, Any]] = []
    for path in sorted(out.glob(f"{kind}-*.json")):
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
            calls += [dict(c) for c in body["calls"]]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise UnreadableReceiptError(path.name) from exc
    return calls


def counted(call: Mapping[str, Any]) -> bool:
    """A call against the 12: it reached a model, or may have (its outcome is unknown, or it timed
    out with its request possibly in flight)."""
    return reached_model(call) or call.get("exit_code") == "started" or bool(call.get("timed_out"))


def remaining(earlier: Sequence[Mapping[str, Any]]) -> int:
    """Launches still allowed. A run stops at its first call that does not succeed, and a call
    that succeeds reached a model, so a plan this long keeps both caps."""
    calls = sum(1 for c in earlier if counted(c))
    return max(0, min(MAX_CALLS - calls, MAX_CALLS + SPARE - len(earlier)))


def planned(earlier: list[dict[str, Any]], auth_source: str | None) -> list[Probe]:
    """The probes still to make: none a model already answered or launched twice, call 1 only
    without --auth-source, and no more than `remaining` allows."""
    ran = {c.get("probe") for c in earlier if reached_model(c)}
    tries = Counter(c.get("probe") for c in earlier)
    plan = [p for p in PROBES if p.name not in ran and tries[p.name] < MAX_TRIES]
    plan = plan if auth_source else plan[:1]
    return plan[: remaining(earlier)]


def conclude(receipt: dict[str, Any], every: list[dict[str, Any]]) -> None:
    receipt["effort_verdict"] = effort_verdict(every)
    receipt["effort_evidence"] = "one low and one high call per tier: weak evidence"
    neither = [c for c in every if c.get("probe") == "haiku-neither" and reached_model(c)]
    receipt["context_control_valid"] = bool(neither) and bool(
        (neither[-1].get("answer") or {}).get("canary")
    )  # the flags' comparison counts only if the planted CLAUDE.md showed without them


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T2 stage-4 CLI probe (D-0)")
    parser.add_argument("--attest-extra-usage-off", action="store_true", required=True,
                        help="Jeff attests that paid extra usage is off")  # fmt: skip
    parser.add_argument("--auth-source", help="the subscription's apiKeySource, from run 1")
    parser.add_argument("--claude", default="claude")
    args = parser.parse_args(argv)
    return guarded(lambda: run(args))


def guarded(body: Callable[[], int]) -> int:
    """Run `body` outside any Claude Code session, holding the lock on the receipts folder (the
    probe's and the capture's alike), with SIGTERM and SIGHUP raised as an interrupt."""
    if names := in_session(os.environ):
        print(f"refused: {', '.join(names)} set; run this outside any Claude Code session"
              " (design, D-2)", file=sys.stderr)  # fmt: skip
        return 4
    OUT.mkdir(parents=True, exist_ok=True)
    folder = os.open(OUT, os.O_RDONLY)  # the folder itself is locked: no lock file to commit
    try:
        fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(folder)
        print("refused: another probe run holds the lock", file=sys.stderr)
        return 5

    def hang_up(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt  # closing Terminal or a kill: the call's group goes too

    before = {sig: signal.signal(sig, hang_up) for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        return body()
    finally:
        for sig, handler in before.items():
            signal.signal(sig, handler)
        os.close(folder)  # closing releases the lock


def dump(body: Mapping[str, Any]) -> Path:
    """The body in a temporary file beside the receipts; the name never matches `probe-*.json`."""
    tmp = OUT / f".write-{os.getpid()}-{time.monotonic_ns()}.tmp"
    tmp.write_text(json.dumps(body, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return tmp


def new_receipt(stamp: str, body: Mapping[str, Any], kind: str = "probe") -> Path:
    """A receipt created whole and exclusively (a hard link fails if the name exists), so no two
    runs share one and an interrupted start never leaves an empty receipt (m-15)."""
    tmp = dump(body)
    try:
        for n in range(100):
            out = OUT / (f"{kind}-{stamp}.json" if n == 0 else f"{kind}-{stamp}-{n}.json")
            with contextlib.suppress(FileExistsError):
                os.link(tmp, out)
                return out
    finally:
        tmp.unlink()
    raise FileExistsError(stamp)


def run(args: argparse.Namespace) -> int:
    """One locked run: plan, launch each probe after recording it, and conclude."""
    claude = shutil.which(args.claude) or args.claude
    try:
        earlier = calls_so_far(OUT)
    except UnreadableReceiptError as exc:
        print(f"refused: earlier receipt {exc} cannot be read", file=sys.stderr)
        return 5
    plan = planned(earlier, args.auth_source)
    if not plan:
        calls = sum(1 for c in earlier if counted(c))
        print(f"refused: {calls} calls and {len(earlier)} launches made already (caps "
              f"{MAX_CALLS} and {MAX_CALLS + SPARE})", file=sys.stderr)  # fmt: skip
        return 5
    env = environment(os.environ)
    home = Path(env.get("HOME", str(Path.home())))
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    receipt: dict[str, Any] = {"probe": "T2 stage-4 CLI probe (D-0)", "utc": stamp,
        "extra_usage_off_attested": True, "auth_source_expected": args.auth_source,
        "env_names": sorted(env), "user_claude_md": user_claude_md(home),
        "before": {"version": version(claude, env), "projects_files": projects_count(home)},
        "calls_before_this_run": len(earlier), "calls": []}  # fmt: skip

    try:
        out = new_receipt(stamp, receipt)
    except OSError as exc:  # before any launch: nothing is counted
        print(f"refused: the receipt cannot be created ({type(exc).__name__})", file=sys.stderr)
        return 5

    def write() -> None:  # whole or not at all: an interrupt never truncates a receipt
        dump(receipt).replace(out)

    stop = None
    for probe in plan:
        receipt["calls"].append({"probe": probe.name, "tier": probe.tier, "exit_code": "started"})
        write()  # before the launch: a launch never goes unrecorded (Fable on #154, B-6)
        result = call(probe, env, claude)
        receipt["calls"][-1] = result
        write()
        answer = result.get("answer") or {}
        print(f"{probe.name}: exit {result['exit_code']}, success {succeeded(result)}, "
              f"answer ready={answer.get('ready')} canary={answer.get('canary')}")  # fmt: skip
        source = (result.get("init") or {}).get("apiKeySource")
        result["model_exact"] = models_of(result) == {probe.tier}
        if not succeeded(result):
            stop = f"{probe.name} did not succeed"
        elif source != args.auth_source:
            stop = f"auth source is {source!r}; confirm it is the subscription, then rerun"
        if stop:
            write()
            break
    receipt["stopped"] = stop
    receipt["after"] = {"version": version(claude, env), "projects_files": projects_count(home)}
    conclude(receipt, [*earlier, *receipt["calls"]])
    write()
    print(f"probe receipt: {out.relative_to(ROOT)}" + (f" (stopped: {stop})" if stop else ""))
    return 6 if stop else 0


if __name__ == "__main__":
    sys.exit(main())
