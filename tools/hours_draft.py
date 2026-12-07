"""Draft one UTC day's hour rows from a Claude Code session transcript (CONTRIBUTING, Hours).

The tool does the counting from the session's own timestamps, so a row never ends at a guess.
From a transcript (one JSON object per line) it reads only: each entry's timestamp, type,
`origin` and meta or sidechain flag (sidechains are skipped); each tool call's `id`, name,
`run_in_background`, `model` and positive integer `pullNumber` or `issue_number`; each tool
result's `tool_use_id`, and the agent ID an async agent launch reports; a task notification's
`<task-id>` and `<status>`, and an agent reply's sender; and Jeff's messages, typed or queued,
that are exactly approval lines (`Y A-NN`, several allowed, parentheticals around them never
read for IDs). Nothing else is printed.

The lead's rows (`opus`, `bot-attended`, ADR-0006) count its own entries and tool results,
except Jeff's answers (`AskUserQuestion`, `ExitPlanMode`). Activity closer than `--gap` minutes
forms one block; a longer gap counts only while one of the lead's calls awaits a result that is
seen within `--wait` minutes (a long command). A background agent holds nothing: its run is its
own row (`fable` or `engineer`, `unattended-agent`, charged N), from its launch to its first
terminal notice or reply before any relaunch of its ID. A wait or run whose end is never seen
gives nothing, so every row ends at an action that happened.

Blocks are cut at midnight and split past 600 minutes (hours_lint). Each is one row,
`HH:MM-HH:MM`, its end minute inclusive (minutes = end - start; a block within one minute is
start to start+1). Each approval line is its own `jeff-approval` row, but the same IDs again
within 10 minutes (a queued message delivered later) add none. Notes name the PRs touched,
within 80 characters, and are left for the lead to finish.

    uv run python tools/hours_draft.py TRANSCRIPT 2026-11-15 --week 5
"""

import argparse
import csv
import json
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

ITEM, STEP = "M7", "W1-40"  # the lead's current item and step; the lead edits rows that differ
GAP = 8  # minutes: a longer idle gap, with nothing waiting, ends a block
WAIT = 120  # minutes: the longest wait that holds a gap open
NOTE, LONGEST = 80, 600  # characters in a note, minutes in a row (hours_lint)
JEFFS = {"AskUserQuestion", "ExitPlanMode"}  # calls that wait on Jeff
ID = r"[A-Za-z0-9_-]+"
APPROVAL = re.compile(r"\s*(?:Y A-[0-9]{1,6}\s*)+")
PAREN = re.compile(r"\([^()]*\)")
LAUNCH = re.compile(rf"(?:running in background with ID: |agentId: )({ID})")
TASK = re.compile(rf"<task-id>({ID})</task-id>")
STATUS = re.compile(r"<status>([a-z_]+)</status>")
TERMINAL = {"completed", "failed", "killed", "stopped", "cancelled", "error"}
COLUMNS = ["entry_id", "date", "week", "who", "mode", "item", "step", "minutes", "charged",
           "pr", "note"]  # fmt: skip


@dataclass
class Action:
    when: datetime
    opened: list[str] = field(default_factory=list)  # the lead's tool calls
    closed: list[str] = field(default_factory=list)  # their results
    prs: list[int] = field(default_factory=list)


@dataclass
class Block:
    start: datetime
    end: datetime
    prs: list[int] = field(default_factory=list)
    who: str = "opus"


@dataclass
class Log:
    actions: list[Action] = field(default_factory=list)
    approvals: list[tuple[datetime, list[str]]] = field(default_factory=list)
    jobs: list[tuple[datetime, str, str]] = field(default_factory=list)  # start, agent ID, who
    ends: dict[str, list[datetime]] = field(default_factory=dict)  # agent ID: its notices
    calls: dict[str, dict[str, Any]] = field(default_factory=dict)


def _when(entry: dict[str, Any]) -> datetime | None:
    stamp = entry.get("timestamp")
    if not isinstance(stamp, str):
        return None
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def _text(content: object) -> str:
    """A message's or tool result's text, whether a string or a list of blocks."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return " ".join(_text(b.get("text", b.get("content", ""))) if isinstance(b, dict) else ""
                    for b in content)  # fmt: skip


def _pr(value: object) -> int | None:
    return value if type(value) is int and value > 0 else None


def _approval(text: str) -> list[str] | None:
    """The IDs of an approval line, read outside its parentheticals; None if it is not one."""
    while (bare := PAREN.sub(" ", text)) != text:
        text = bare
    return re.findall(r"A-[0-9]+", text) if APPROVAL.fullmatch(text) else None


def _launched(call: dict[str, Any], text: str) -> tuple[str, str] | None:
    """The agent ID and who of a background agent this call started, if it started one."""
    given: dict[str, Any] = call["input"] if isinstance(call.get("input"), dict) else {}
    background = given.get("run_in_background") or text.startswith("Async agent launched")
    if call.get("name") != "Agent" or not background or not (job := LAUNCH.search(text)):
        return None
    return job.group(1), "fable" if given.get("model") == "fable" else "engineer"


def _message(text: str, origin: object, when: datetime, log: Log) -> None:
    """A message to the lead: a job's notice, an agent's reply, or Jeff's message."""
    source: dict[str, Any] = origin if isinstance(origin, dict) else {}
    sender = source.get("senderTaskId", source.get("from"))
    if "<task-notification>" in text:
        task, status = TASK.search(text), STATUS.search(text)
        if task and status and status.group(1) in TERMINAL:
            log.ends.setdefault(task.group(1), []).append(when)
    elif source.get("kind") == "peer" and isinstance(sender, str):
        log.ends.setdefault(sender, []).append(when)
    elif source.get("kind") in (None, "human") and (approved := _approval(text)) is not None:
        log.approvals.append((when, approved))


def _entry(entry: dict[str, Any], when: datetime, log: Log) -> None:
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    parts = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    results = [b for b in parts if b.get("type") == "tool_result"]
    if entry.get("type") == "assistant":
        made = [b for b in parts if b.get("type") == "tool_use"]
        log.calls |= {c["id"]: c for c in made if isinstance(c.get("id"), str)}
        given = [c["input"] for c in made if isinstance(c.get("input"), dict)]
        named = [i.get(k) for i in given for k in ("pullNumber", "issue_number")]
        prs = [p for v in named if (p := _pr(v)) is not None]
        opened = [
            c["id"] for c in made if isinstance(c.get("id"), str) and c.get("name") not in JEFFS
        ]
        log.actions.append(Action(when, opened=opened, prs=prs))
    elif entry.get("type") == "user" and results:
        calls = [(r, log.calls.get(str(r.get("tool_use_id")), {})) for r in results]
        mine = [(r, c) for r, c in calls if c.get("name") not in JEFFS]
        for r, c in mine:
            if job := _launched(c, _text(r.get("content"))):
                log.jobs.append((when, *job))
        if mine:
            log.actions.append(Action(when, closed=[str(r.get("tool_use_id")) for r, _ in mine]))
    elif entry.get("type") == "user" and not entry.get("isMeta"):
        _message(_text(content), entry.get("origin"), when, log)
    elif entry.get("type") == "attachment" and isinstance(entry.get("attachment"), dict):
        queued = entry["attachment"]
        if queued.get("type") == "queued_command" and isinstance(queued.get("prompt"), str):
            _message(queued["prompt"], queued.get("origin"), when, log)


def events(lines: Iterable[str]) -> Log:
    """The lead's activity, agent runs and Jeff's approval lines, from a transcript's lines."""
    log = Log()
    for line in lines:
        try:
            entry = json.loads(line)
            when = _when(entry) if isinstance(entry, dict) else None
            if when is not None and not entry.get("isSidechain"):
                _entry(entry, when, log)
        except (ValueError, RecursionError):  # bad JSON, or an integer over Python's limit
            continue
    return log


def blocks(actions: Sequence[Action], gap: int = GAP, wait: int = WAIT) -> list[Block]:
    """Group the lead's activity into work blocks. A gap longer than `gap` minutes starts a new
    block unless a call is open: one whose result is seen within `wait` minutes of it."""
    ordered = sorted(actions, key=lambda x: x.when)
    ends: dict[str, list[datetime]] = {}
    for a in ordered:
        for key in a.closed:
            ends.setdefault(key, []).append(a.when)
    out: list[Block] = []
    open_: set[str] = set()
    limit = timedelta(minutes=wait)
    for a in ordered:
        if not out or (not open_ and a.when - out[-1].end > timedelta(minutes=gap)):
            out.append(Block(a.when, a.when))
        out[-1].end = a.when
        out[-1].prs += [p for p in a.prs if p not in out[-1].prs]
        open_ -= set(a.closed)
        open_ |= {k for k in a.opened
                  if any(a.when < t <= a.when + limit for t in ends.get(k, []))}  # fmt: skip
    return out


def runs(jobs: Sequence[tuple[datetime, str, str]], ends: dict[str, list[datetime]]) -> list[Block]:
    """Each background agent's run, from its launch to its first end before a relaunch."""
    out: list[Block] = []
    ordered = sorted(jobs)
    for i, (start, key, who) in enumerate(ordered):
        relaunch = next((s for s, k, _ in ordered[i + 1 :] if k == key), None)
        seen = [t for t in ends.get(key, []) if start < t and (relaunch is None or t < relaunch)]
        if seen:
            out.append(Block(start, min(seen), who=who))
    return out


def _minute(t: datetime) -> datetime:
    return t.replace(second=0, microsecond=0)


def _fit(names: Sequence[str], render: str, empty: str = "") -> str:
    """`render` with `{}` replaced by the names (or `empty`), dropping names from the end, with a
    count, to fit 80 characters."""
    keep = len(names)
    while True:
        more = f"+{len(names) - keep}" if keep < len(names) else ""
        note = render.format(" ".join([*names[:keep], more]).strip() or empty)
        if len(note) <= NOTE or keep == 0:
            return note
        keep -= 1


def rows(day: date, week: int, found: Sequence[Block],
         approvals: Sequence[tuple[datetime, list[str]]]) -> list[dict[str, str]]:  # fmt: skip
    """The day's draft rows: each block cut at midnight, and one row per approval line."""
    start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    stop = start + timedelta(days=1)
    drafts: list[tuple[datetime, dict[str, str]]] = []
    for b in found:
        if b.start >= stop or (b.start < start and b.end <= start):
            continue  # a block that only touches this day's first instant is the day before's
        a = _minute(max(b.start, start))
        z = max(stop if b.end >= stop else _minute(b.end), a + timedelta(minutes=1))
        names = [f"#{p}" for p in b.prs]
        lead = b.who == "opus"
        while a < z:
            c = min(z, a + timedelta(minutes=LONGEST))
            end = "24:00" if c == stop else f"{c:%H:%M}"
            note = _fit(names, f"{{}}: TODO ({a:%H:%M}-{end} UTC)", "no PR" if lead else "run")
            drafts.append((a, {"who": b.who, "mode": "bot-attended" if lead else "unattended-agent",
                               "minutes": str(int((c - a).total_seconds() // 60)),
                               "charged": "Y" if lead else "N", "note": note}))  # fmt: skip
            a = c
    kept: list[tuple[datetime, list[str]]] = []
    for when, ids in sorted(approvals):
        if kept and kept[-1][1] == ids and when - kept[-1][0] <= timedelta(minutes=10):
            continue  # the same approval again: a queued message delivered later
        kept.append((when, ids))
        if start <= when < stop:
            note = _fit([f"Y {i}" for i in ids], f'"{{}}": TODO ({when:%H:%M} UTC)')
            drafts.append((when, {"who": "jeff", "mode": "jeff-approval", "minutes": "1",
                                  "charged": "Y", "note": note}))  # fmt: skip
    out: list[dict[str, str]] = []
    counts: dict[str, int] = {}
    for _, d in sorted(drafts, key=lambda x: x[0]):
        counts[d["who"]] = counts.get(d["who"], 0) + 1
        out.append({"entry_id": f"H-{day:%Y%m%d}-{d['who']}-{counts[d['who']]:02d}",
                    "date": day.isoformat(), "week": str(week), "who": d["who"],
                    "mode": d["mode"], "item": ITEM, "step": STEP, "minutes": d["minutes"],
                    "charged": d["charged"], "pr": "", "note": d["note"]})  # fmt: skip
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draft one UTC day's hour rows.")
    parser.add_argument("transcript", type=Path)
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("--week", type=int, required=True)
    parser.add_argument("--gap", type=int, default=GAP, choices=range(1, 61), metavar="1-60")
    parser.add_argument("--wait", type=int, default=WAIT, choices=range(1, 481), metavar="1-480")
    args = parser.parse_args(argv)
    with args.transcript.open(encoding="utf-8", errors="replace") as f:
        log = events(f)
    found = blocks(log.actions, args.gap, args.wait) + runs(log.jobs, log.ends)
    writer = csv.DictWriter(sys.stdout, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows(args.day, args.week, found, log.approvals))
    return 0


if __name__ == "__main__":
    sys.exit(main())
