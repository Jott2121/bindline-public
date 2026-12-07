"""T2's capture of what the CLI adds (docs/t2/hosted-cli-design.md, "the capture (Y A-80)").

Run by Jeff on his Mac with every Claude Code session closed (C-1 stops the run if the number of
files in the CLI's projects folder changes while it runs), with at most 5 launches in all
(Y A-80's 4, plus the control), each written to a `capture-*.json` receipt before it starts.
Without the probe's template call on file, nothing is launched. Every call runs with the CLI's
added text pinned (`probe.PINNED`). C-1 is the one read: Haiku, the template and `READY`,
persistence on; its transcript folder must be absent before and exactly the call's after
(`transcript`), and is removed once read, or unread if no model answered (then C-1 is
repeated). The control is C-1 again with persistence off and no read; C-2 and C-3 are the
one-word system prompt on Sonnet and on Opus. A further launch only repeats a call that
certainly reached no model. The receipt adds the redacted entries and the input totals of C-1
and the control against the probe's template call. A failed guard, read or check stops the run.
Jeff reads the printout before he commits, and `--scrub KIND` keeps a kind by its kind and
lengths only.

    uv run python tools/t2/capture.py --attest-extra-usage-off --auth-source none
"""

import argparse
import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.t2 import probe, transcript
from tools.t2.probe import READY, TIERS, Probe

MAX_LAUNCHES = 5  # Y A-80's 4, plus the control (2026-11-15, Jeff's high-stakes Y)
CROSS_CHECK = 5  # tokens: C-1 or the control against the probe's template call
CONTROL = Probe("control-template-ready", TIERS[0], "template", READY)  # C-1, persistence off
CAPTURES = (
    Probe("capture-read", TIERS[0], "template", READY, persist=True),
    CONTROL,
    Probe("sonnet-one-word-system", TIERS[1], "Answer.", READY),
    Probe("opus-one-word-system", TIERS[2], "Answer.", READY),
)
TOTAL = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def planned(earlier: Sequence[Mapping[str, Any]]) -> list[Probe]:
    """The captures not yet launched, or launched and certainly unanswered (a call that was
    started, timed out or reached a model is never repeated), within the launches; a capture
    a guard stopped before its launch started no process and uses none of them."""
    done = {c.get("probe") for c in earlier if probe.counted(c)}
    launched = [c for c in earlier if c.get("exit_code") != "not launched"]
    return [c for c in CAPTURES if c.name not in done][: max(0, MAX_LAUNCHES - len(launched))]


def total(call: Mapping[str, Any]) -> int | None:
    usage = (call.get("result") or {}).get("usage") or {}
    return sum(int(usage.get(k, 0)) for k in TOTAL) if usage else None


def control_passed(out: Path) -> bool:
    """Whether an earlier capture receipt holds a control that passed: within 5 tokens of the
    probe, and the call itself a success on the expected auth source."""
    for path in out.glob("capture-*.json"):
        body = json.loads(path.read_text(encoding="utf-8"))
        check = body.get("control_check") if isinstance(body.get("control_check"), dict) else {}
        calls = [c for c in body.get("calls", []) if c.get("probe") == CONTROL.name]
        if check.get("ok") is True and any(
            probe.succeeded(c) and (c.get("init") or {}).get("apiKeySource")
            == body.get("auth_source_expected") for c in calls):  # fmt: skip
            return True
    return False


def cross_check(c1: Mapping[str, Any], probes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """C-1's input total against the probe's template call (not proof the transcript is all)."""
    ready = [c for c in probes
             if c.get("probe") == "haiku-template-ready" and probe.succeeded(c)]  # fmt: skip
    probe_total = total(ready[-1]) if ready else None
    mine = total(c1)
    ok = None if mine is None or probe_total is None else abs(mine - probe_total) <= CROSS_CHECK
    return {"capture_total": mine, "probe_total": probe_total, "within": CROSS_CHECK, "ok": ok}


def session_id(lines: Sequence[str]) -> str:
    """The `init` event's session id, which names the call's transcript ("" if none: refused)."""
    for line in lines:
        with contextlib.suppress(ValueError):
            event = json.loads(line)
            if isinstance(event, dict) and event.get("subtype") == "init":
                return str(event.get("session_id") or "")
    return ""


def left(folders: Sequence[Path]) -> None:
    if any(f.exists() for f in folders):
        print("the capture's transcript folder was left; remove it by hand", file=sys.stderr)


def read_once(c: Probe, env: Mapping[str, str], claude: str, home: Path) -> dict[str, Any]:
    """C-1: a new directory whose transcript folder is absent, the call, the guarded read."""
    projects = home / ".claude" / "projects"
    cwd = Path(tempfile.mkdtemp(prefix="t2-capture-"))
    try:
        folders = transcript.candidates(projects, cwd)
        if any(f.exists() or f.is_symlink() for f in folders):
            raise transcript.GuardError("the transcript folder existed before the call")
    except transcript.GuardError as exc:
        shutil.rmtree(cwd, ignore_errors=True)
        return {"probe": c.name, "tier": c.tier, "exit_code": "not launched", "guard": str(exc)}
    secrets = [str(home), str(cwd), str(cwd.resolve()), *(f.name for f in folders),
               env.get("USER", ""), env.get("LOGNAME", "")]  # fmt: skip
    raw: list[str] = []
    try:
        result = probe.call(c, env, claude, cwd=cwd, raw=raw)
    except BaseException:  # an interrupt: the transcript is removed unread, never left
        with contextlib.suppress(transcript.GuardError, OSError):
            if session_id(raw):
                shutil.rmtree(transcript.transcript(projects, folders, session_id(raw)).parent)
        left(folders)
        raise
    try:
        if not session_id(raw):
            raise transcript.GuardError("the call's init event named no session")
        path = transcript.transcript(projects, folders, session_id(raw))
    except transcript.GuardError as exc:
        result["transcript"] = {"read": False, "removed": False, "guard": str(exc)}
        left(folders)
        return result
    entries, error = None, None
    try:
        if probe.reached_model(result):
            entries = transcript.read(path, ("user", "assistant"), [*secrets, session_id(raw)])
    except (OSError, ValueError, RecursionError) as exc:
        error = type(exc).__name__
    finally:
        shutil.rmtree(path.parent)
    result["transcript"] = {"read": entries is not None, "removed": True, "entries": entries,
                            **({"error": error} if error else {})}  # fmt: skip
    return result


def run(args: argparse.Namespace) -> int:
    """One locked run: plan, launch each capture after recording it, and conclude."""
    claude = shutil.which(args.claude) or args.claude
    try:
        earlier = probe.calls_so_far(probe.OUT, "capture")
        probes = probe.calls_so_far(probe.OUT)  # read before any launch: a read is never lost
    except probe.UnreadableReceiptError as exc:
        print(f"refused: earlier receipt {exc} cannot be read", file=sys.stderr)
        return 5
    plan = planned(earlier)
    if (
        any(c.persist or c is CONTROL for c in plan)
        and cross_check({}, probes)["probe_total"] is None
    ):
        print("refused: no probe template call to check C-1 or the control against",
              file=sys.stderr)  # fmt: skip
        return 5
    tried = any(c.get("probe") == CONTROL.name and probe.counted(c) for c in earlier)
    if tried and not control_passed(probe.OUT):  # C-2 and C-3 only after a control that passed
        print("refused: the control was launched and did not pass its check", file=sys.stderr)
        return 5
    if not plan:
        print(f"refused: no capture left within {MAX_LAUNCHES} launches", file=sys.stderr)
        return 5
    env = probe.environment(os.environ)
    home = Path(env.get("HOME", str(Path.home())))
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    receipt: dict[str, Any] = {"capture": "T2 capture of the CLI's added text (Y A-80)",
        "utc": stamp, "extra_usage_off_attested": True, "auth_source_expected": args.auth_source,
        "env_names": sorted(env), "pinned": probe.PINNED, "launches_before_this_run": len(earlier),
        "before": {"version": probe.version(claude, env),
                   "projects_files": probe.projects_count(home)}, "calls": []}  # fmt: skip
    try:
        out = probe.new_receipt(stamp, receipt, "capture")
    except OSError as exc:  # before any launch: nothing is counted
        print(f"refused: the receipt cannot be created ({type(exc).__name__})", file=sys.stderr)
        return 5

    def write() -> None:
        probe.dump(receipt).replace(out)

    stop = None
    for c in plan:
        count = probe.projects_count(home)
        receipt["calls"].append({"probe": c.name, "tier": c.tier, "exit_code": "started"})
        write()  # before the launch: a launch never goes unrecorded
        result = read_once(c, env, claude, home) if c.persist else probe.call(c, env, claude)
        receipt["calls"][-1] = result
        write()  # the result, and C-1's read, are kept before anything else can fail
        if c.persist:  # only C-1 may touch the projects folder, and it must leave it as it was
            result["projects_files_change"] = probe.projects_count(home) - count
        read = result.get("transcript") or {}
        checked = "cross_check" if c.persist else "control_check" if c is CONTROL else None
        if checked and probe.reached_model(result):
            receipt[checked] = cross_check(result, probes)
        write()
        source = (result.get("init") or {}).get("apiKeySource")
        stop = (f"{c.name} did not succeed" if not probe.succeeded(result) else None) or (
            f"auth source is {source!r}, not {args.auth_source!r}"
            if source != args.auth_source else None) or (
            f"the transcript was not read ({read.get('guard') or read.get('error')})"
            if c.persist and not read.get("read") else None) or (
            f"{c.name}'s input total is missing or not within 5 tokens of the probe's template"
            " call" if checked and not receipt.get(checked, {}).get("ok") else None) or (
            "the projects folder's file count changed during C-1 (another session?)"
            if result.get("projects_files_change") else None)  # fmt: skip
        if stop:
            break
    receipt["after"] = {"version": probe.version(claude, env),
                        "projects_files": probe.projects_count(home)}  # recorded only  # fmt: skip
    receipt["stopped"] = stop
    write()
    print("Read every line: a bare @handle, or a field a newer CLI adds, is not redacted.")
    for e in (receipt["calls"][0].get("transcript") or {}).get("entries") or []:
        print(
            f"--- {e['kind']} ({e['length']} chars, rendered {e.get('rendered_length')})"
            + (f"\n{e['text']}" if "text" in e else "")
        )
    print(f"capture receipt: {out.relative_to(probe.ROOT)}", f"(stopped: {stop})" if stop else "")
    return 6 if stop else 0


def scrub(kind: str) -> int:
    """Jeff's choice before commit, on every capture receipt (only one holds the read): the
    entries of `kind` keep their kind and lengths. A kind no entry has is refused."""
    found = 0
    for path in sorted(probe.OUT.glob("capture-*.json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        for call in body["calls"]:
            entries = (call.get("transcript") or {}).get("entries") or []
            found += sum(e["kind"] == kind for e in entries)
            if entries:
                call["transcript"]["entries"] = transcript.scrub(entries, kind)
        probe.dump(body).replace(path)
    if not found:
        print(f"refused: no captured entry of kind {kind!r}", file=sys.stderr)
        return 5
    print(f"scrubbed {found} {kind!r} entries")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T2 capture of the CLI's added text (Y A-80)")
    parser.add_argument("--attest-extra-usage-off", action="store_true",
                        help="Jeff attests that paid extra usage is off")  # fmt: skip
    parser.add_argument("--auth-source", help="the subscription's apiKeySource (`none`)")
    parser.add_argument("--scrub", metavar="KIND", help="turn a kind to its kind and length")
    parser.add_argument("--claude", default="claude")
    args = parser.parse_args(argv)
    if args.scrub:
        return probe.guarded(lambda: scrub(args.scrub))
    if not (args.attest_extra_usage_off and args.auth_source):
        print("refused: --attest-extra-usage-off and --auth-source are required", file=sys.stderr)
        return 2
    return probe.guarded(lambda: run(args))


if __name__ == "__main__":
    sys.exit(main())
