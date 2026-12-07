"""Hour-log lint and weekly roll-up (plan §5.3, ADR-0006). Standard library only.

Checks every `docs/killlog/hours/wkNN/<PR-xx|lead-YYYYMMDD>.csv`: header, closed enums, the date
inside its project week (weeks come from `docs/killlog/budget.csv`, not ISO weeks), `charged`
agreeing with `mode`, every row of a `lead-YYYYMMDD.csv` day file dated that day (Y A-62), and
`entry_id` unique within each week folder. Exit 0 clean, 1 lint errors,
2 unusable budget. `--report --week N` prints approval, bot-attended, charged and unattended
minutes per item against the budget, and the burn checks K6, K6a and K6'.
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DESCRIPTION = "Hour-log lint and weekly roll-up: exit 0 clean, 1 lint errors, 2 unusable budget."
COLUMNS = [
    "entry_id",
    "date",
    "week",
    "who",
    "mode",
    "item",
    "step",
    "minutes",
    "charged",
    "pr",
    "note",
]
BUDGET_COLUMNS = ["week", "start", "end", "item", "minutes"]
WHO = {"jeff", "elon", "opus", "engineer", "research", "writing", "fable", "grok"}
MODES = ("jeff-approval", "bot-attended", "unattended-agent")
ITEM = re.compile(r"M(1[0-3]|[1-9])|A[1-9]|S[1-367]|C")  # S4 and S5 dropped (ADR-0019)
STEP = re.compile(r"W\d{1,2}-(\d{2}[a-z]?|L\d)")
PR = re.compile(r"PR-\d{2}(?:[a-z]\d?)?")
ENTRY = re.compile(r"H-(\d{8})-([a-z]+)-\d{2}")
FILE = re.compile(r"(PR-\d{2}(?:[a-z]\d?)?|lead-\d{8})\.csv")
FOLDER = re.compile(r"wk(\d{2})")
URL = re.compile(r"https?:|www\.|://", re.IGNORECASE)
MAX_NOTE, MAX_MINUTES = 80, 600
SPINE = {f"M{n}" for n in range(1, 8)}  # the research spine, M1-M7 [P3 §3.2]
CHECKS = (("K6", 4, 20.0, False), ("K6a", 6, 15.0, True), ("K6'", 9, 30.0, False))


class BudgetError(Exception):
    """The budget file is unusable: exit 2."""


@dataclass(frozen=True)
class Week:
    start: date
    end: date
    minutes: dict[str, int]


@dataclass(frozen=True)
class Row:
    week: int
    mode: str
    item: str
    minutes: int


def load_budget(path: Path) -> dict[int, Week]:
    weeks: dict[int, Week] = {}
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            records = list(csv.reader(fh))
    except OSError as exc:
        raise BudgetError(f"cannot read the budget file {path} ({type(exc).__name__})") from None
    if not records or records[0] != BUDGET_COLUMNS:
        raise BudgetError(f"budget header must be {','.join(BUDGET_COLUMNS)}")
    for line, cells in enumerate(records[1:], 2):
        try:
            week, start, end = (
                int(cells[0]),
                date.fromisoformat(cells[1]),
                date.fromisoformat(cells[2]),
            )
            item, minutes = cells[3], int(cells[4])
        except (ValueError, IndexError):
            raise BudgetError(f"budget line {line} is malformed") from None
        known = weeks.setdefault(week, Week(start, end, {}))
        if (known.start, known.end) != (start, end) or not ITEM.fullmatch(item) or start > end:
            raise BudgetError(f"budget line {line} is inconsistent")
        known.minutes[item] = minutes
    return weeks


def _iso(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _problems(cells: list[str], weeks: dict[int, Week], folder_week: int) -> list[str]:
    if len(cells) != len(COLUMNS):
        return [f"expected {len(COLUMNS)} columns, found {len(cells)}"]
    entry_id, day, week, who, mode, item, step, minutes, charged, pr, note = cells
    m = ENTRY.fullmatch(entry_id)
    when = _iso(day)
    span = weeks.get(int(week)) if week.isdigit() else None
    rules = [
        (
            m is not None and m[1] == day.replace("-", "") and m[2] == who,
            "entry_id must be H-<YYYYMMDD of date>-<who>-<nn>",
        ),
        (when is not None, "date is not YYYY-MM-DD"),
        (span is not None, "week is not in the budget"),
        (
            span is None or when is None or span.start <= when <= span.end,
            f"date is outside week {week}",
        ),
        (
            not week.isdigit() or int(week) == folder_week,
            f"week {week} is filed in folder wk{folder_week:02d}",
        ),
        (who in WHO, "who is not a known source"),
        (mode in MODES, "mode is not jeff-approval, bot-attended or unattended-agent"),
        (
            (who == "jeff") == (mode == "jeff-approval"),
            "jeff-approval rows, and only they, have who=jeff",
        ),
        (ITEM.fullmatch(item) is not None, "item is not M1-M13, A1-A9, S1-S3, S6, S7 or C"),
        (STEP.fullmatch(step) is not None, "step is not a W<week>-<nn> step ID"),
        (
            minutes.isdigit() and 1 <= int(minutes) <= MAX_MINUTES,
            f"minutes must be an integer from 1 to {MAX_MINUTES}",
        ),
        (
            charged == ("N" if mode == MODES[2] else "Y"),
            "charged must be N for unattended-agent and Y otherwise",
        ),
        (not pr or PR.fullmatch(pr) is not None, "pr must be empty or PR-<nn>[x[n]]"),
        (
            len(note) <= MAX_NOTE and not URL.search(note),
            f"note must be at most {MAX_NOTE} characters with no URL",
        ),
    ]
    return [message for ok, message in rules if not ok]


def lint(root: Path, weeks: dict[int, Week]) -> tuple[list[Row], list[str]]:
    rows: list[Row] = []
    errors: list[str] = []
    seen: dict[str, set[str]] = defaultdict(set)
    for path in sorted(root.rglob("*.csv")):
        rel = path.relative_to(root).as_posix()
        folder = FOLDER.fullmatch(path.parent.name)
        if not folder or path.parent.parent != root or not FILE.fullmatch(path.name):
            errors.append(
                f"{rel}:0: files go in wkNN/ and are named PR-<nn>[x[n]].csv or lead-<YYYYMMDD>.csv"
            )
            continue
        with path.open(encoding="utf-8", newline="") as fh:
            records = list(csv.reader(fh))
        stem = path.stem.removeprefix("lead-")
        day = f"{stem[:4]}-{stem[4:6]}-{stem[6:]}" if path.stem.startswith("lead-") else ""
        if not records or records[0] != COLUMNS:
            errors.append(f"{rel}:1: header must be {','.join(COLUMNS)}")
            continue
        for line, cells in enumerate(records[1:], 2):
            problems = _problems(cells, weeks, int(folder[1]))
            if day and len(cells) > 1 and cells[1] != day:
                problems.append(f"date must be {day}, the day file's date")
            if cells and cells[0] in seen[folder[1]]:
                problems.append(f"duplicate entry_id {cells[0]} in wk{folder[1]}")
            seen[folder[1]].add(cells[0] if cells else "")
            errors += [f"{rel}:{line}: {p}" for p in problems]
            if not problems:
                rows.append(Row(int(cells[2]), cells[4], cells[5], int(cells[7])))
    return rows, errors


def _order(item: str) -> tuple[int, int]:
    return ("MASC".index(item[0]), int(item[1:] or 0))


def report(rows: list[Row], weeks: dict[int, Week], week: int) -> str:
    if week not in weeks:
        raise BudgetError(f"week {week} is not in the budget")
    span = weeks[week]
    per: dict[str, dict[str, int]] = defaultdict(lambda: dict.fromkeys(MODES, 0))
    for r in rows:
        if r.week == week:
            per[r.item][r.mode] += r.minutes
    lines = [
        f"week {week} ({span.start} to {span.end})",
        "item approval attended charged unattended budget delta",
    ]
    for item in sorted(set(per) | set(span.minutes), key=_order):
        j, b, a = (per[item][m] for m in MODES)
        budget = span.minutes.get(item, 0)
        lines.append(f"{item} {j} {b} {j + b} {a} {budget} {j + b - budget:+d}")
    charged, budget, over = _cumulative(rows, weeks, week, None)
    lines.append(f"Must through week {week}: charged {charged} of {budget} ({over:+.1f}%)")
    for name, due, limit, spine_only in CHECKS:
        if week != due:
            lines.append(f"{name} (end of week {due}): not due")
            continue
        over = _cumulative(rows, weeks, week, SPINE if spine_only else None)[2]
        verdict = "FIRES" if over > limit else "OK"
        lines.append(f"{name} (end of week {due}): {verdict} ({over:+.1f}% vs {limit:.0f}%)")
    return "\n".join(lines)


def _cumulative(
    rows: list[Row], weeks: dict[int, Week], week: int, keep: set[str] | None
) -> tuple[int, int, float]:
    """Charged and budgeted Must minutes through `week`, optionally only for `keep` items."""

    def must(item: str) -> bool:
        return item[0] in "MA" and (keep is None or item in keep)

    charged = sum(r.minutes for r in rows if r.week <= week and r.mode != MODES[2] and must(r.item))
    budget = sum(m for w, s in weeks.items() if w <= week for i, m in s.minutes.items() if must(i))
    return charged, budget, (100.0 * (charged - budget) / budget if budget else 0.0)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hours_lint.py", description=DESCRIPTION)
    parser.add_argument("root", nargs="?", type=Path, default=REPO / "docs" / "killlog" / "hours")
    parser.add_argument("--budget", type=Path, default=REPO / "docs" / "killlog" / "budget.csv")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--week", type=int, default=1)
    ns = parser.parse_args(argv)
    try:
        weeks = load_budget(ns.budget)
        rows, errors = lint(ns.root, weeks)
        for error in errors:
            print(error, file=sys.stderr)
        if errors:
            return 1
        print(report(rows, weeks, ns.week) if ns.report else f"hours: clean ({len(rows)} rows)")
    except BudgetError as exc:
        print(f"hours: budget error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
