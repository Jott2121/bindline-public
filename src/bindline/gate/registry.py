"""The gate's other inputs: the card registry with its events file, the task-class map and the
rules files (`docs/gate/design.md`, G-1). Each loader returns its contents or raises
`InputRefused` listing every problem, so the gate never runs on part of an input (invariant vii).

Two card rules carried from M2 by name (`docs/killlog/status-wk01.md`, "M2 exit") live here:
- **V-14**: two cards with one `card_id` in a registry are refused (build plan §3.7);
- **EST-N** (the `Estimate.n` rule): an estimate whose `ci_method` is `wilson` must carry the 95%
  Wilson interval of its `estimate` and `n`, each bound within `WILSON_TOLERANCE` (PROPOSAL 0.006:
  two-decimal rounding plus slack), so `n` cannot be inflated to narrow a stated interval.
"""

import csv
import io
import math
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

from bindline.cards import classes
from bindline.cards.classes import Vocabulary
from bindline.cards.model import FROZEN_CLASSES, FROZEN_OWNERS, Card, Estimate, Event
from bindline.cards.text import one_line
from bindline.cards.validate import check_text

CHECKS = (
    "not_expired", "grade_supports", "single_claim", "queue_region", "conserves",
    "boundary_stable", "cell_size_at_least", "inside_validated_region", "demand_basis_graded",
    "card_signed", "no_synthetic_support", "evidenced_share",
)  # fmt: skip
SEVERITIES = ("BLOCK", "FLAG")
RULE_KEYS = {"id", "owner", "statement", "citation", "severity", "check", "params", "fixtures"}
WILSON_Z = 1.959963984540054
WILSON_TOLERANCE = 0.006  # PROPOSAL
RULE_ID = re.compile(r"R-[A-Z]+-\d{2}", re.ASCII)  # as in the plan's R-EVID-02
INSTANT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)  # COMMON §1


@dataclass(frozen=True)
class Problem:
    path: str
    where: str
    reason: str

    def __str__(self) -> str:
        """The REFUSE line, with a long key or value cut so one bad field cannot flood the output;
        the full text stays on the fields (#236 m-5)."""
        where = one_line(self.where, 80) or "-"
        return f"REFUSE {one_line(self.path, 200)} {where}: {one_line(self.reason, 500)}"


class InputRefused(Exception):  # noqa: N818 - the gate's name for the outcome (exit 30)
    def __init__(self, problems: list[Problem]) -> None:
        self.problems = sorted(set(problems), key=lambda p: (p.path, p.where, p.reason))
        super().__init__("\n".join(dict.fromkeys(map(str, self.problems))))  # once each (#237 m-5)


@dataclass(frozen=True)
class Rule:
    id: str
    owner: str
    statement: str
    citation: str
    severity: str
    check: str
    params: Mapping[str, Any]


def _read(path: Path) -> str:
    """The file's UTF-8 text, or `InputRefused` naming it: missing, unreadable or not UTF-8."""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputRefused([Problem(path.name, "", f"cannot read: {type(exc).__name__}")]) from None


def _toml(path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(_read(path))
    except (tomllib.TOMLDecodeError, ValueError, RecursionError) as exc:  # (#235 m-2, m-4)
        why = str(exc) if type(exc) is tomllib.TOMLDecodeError else classes.unreadable(exc)
        raise InputRefused([Problem(path.name, "", f"not TOML: {why}")]) from None
    if classes.oversized(data):  # a huge hex integer loads, then cannot be printed (#235 m-1)
        raise InputRefused([Problem(path.name, "", "not TOML: an integer too large to read")])
    return data


def wilson(estimate: float, n: int) -> tuple[float, float]:
    """The 95% Wilson score interval for a proportion `estimate` over `n` trials."""
    z2 = WILSON_Z**2
    centre = (estimate + z2 / (2 * n)) / (1 + z2 / n)
    half = WILSON_Z * math.sqrt(estimate * (1 - estimate) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return centre - half, centre + half


def _estimates(card: Card) -> list[tuple[str, Estimate]]:
    metrics = card.metrics
    named = (("success_at_80", metrics.success_at_80), ("success_at_95", metrics.success_at_95))
    return [(name, e) for name, e in (*named, ("rework_rate", metrics.rework_rate)) if e]


def load_cards(folder: Path, vocab: Vocabulary | None = None) -> dict[str, Card]:
    """Every `*.json` card in `folder`, keyed by `card_id` (V-01 to V-15, EST-N), with the rules
    folder's declared task classes and owner roles (A-0006 Change 7)."""
    problems: list[Problem] = []
    cards: dict[str, Card] = {}
    where: dict[str, str] = {}
    if not folder.is_dir():
        raise InputRefused([Problem(str(folder), "", "no such card folder")])
    for path in sorted(folder.glob("*.json")):
        try:
            text = _read(path)
        except InputRefused as refused:
            problems += refused.problems
            continue
        result = check_text(text, vocab)
        if result.card is None:
            problems.append(Problem(path.name, result.rule, result.message))
            continue
        card = result.card
        if card.card_id in cards:
            problems.append(Problem(path.name, "V-14", f"card_id also in {where[card.card_id]}"))
            continue
        for name, est in _estimates(card):
            if est.ci_method != "wilson":
                continue
            try:
                low, high = wilson(est.estimate, est.n)
            except OverflowError:  # n past about 1e308 has no float (#236 m-4)
                problems.append(Problem(path.name, "EST-N", f"{name}: n is too large"))
                continue
            off = max(abs(est.ci_low - low), abs(est.ci_high - high))
            if off > WILSON_TOLERANCE:
                stated = f"[{est.ci_low}, {est.ci_high}]"
                reason = f"{name}: {stated} is not the Wilson interval [{low:.3f}, {high:.3f}]"
                problems.append(Problem(path.name, "EST-N", reason))
        cards[card.card_id], where[card.card_id] = card, path.name
    if problems:
        raise InputRefused(problems)
    return cards


def load_events(path: Path) -> dict[Event, tuple[datetime, ...]]:
    """`events.csv`: `event,instant` rows, UTC instants with `Z` (COMMON §1), sorted per event.
    A file the CSV reader cannot parse (an oversized field, for one) is a refusal."""
    try:
        return _load_events(path)
    except csv.Error as exc:
        raise InputRefused([Problem(path.name, "", f"not a readable CSV file ({exc})")]) from None


def _load_events(path: Path) -> dict[Event, tuple[datetime, ...]]:
    problems: list[Problem] = []
    out: dict[Event, list[datetime]] = {}
    reader = csv.DictReader(io.StringIO(_read(path), newline=""))
    if reader.fieldnames != ["event", "instant"]:
        raise InputRefused([Problem(path.name, "line 1", "header must be event,instant")])
    for row in reader:
        where = f"line {reader.line_num}"
        event, instant = row.get("event") or "", row.get("instant") or ""
        if None in row or None in row.values():
            problems.append(Problem(path.name, where, "wrong number of fields"))
            continue
        if event not in get_args(Event):
            problems.append(Problem(path.name, where, f"{event!r} is not a card event"))
        try:
            parsed = datetime.fromisoformat(instant) if INSTANT.fullmatch(instant) else None
        except ValueError:
            parsed = None
        if parsed is None:
            problems.append(Problem(path.name, where, f"{instant!r} is not a UTC instant with Z"))
        elif event in get_args(Event):
            out.setdefault(event, []).append(parsed)  # type: ignore[arg-type]
    if problems:
        raise InputRefused(problems)
    return {event: tuple(sorted(instants)) for event, instants in out.items()}


def fired_for(card: Card, events: Mapping[Event, tuple[datetime, ...]]) -> dict[Event, datetime]:
    """For each event the card lists, its earliest instant at or after `measured_at` (G-1)."""
    out: dict[Event, datetime] = {}
    for event in card.expiry_events:
        later = [t for t in events.get(event, ()) if t >= card.measured_at]
        if later:
            out[event] = later[0]
    return out


NOT_RULES = ("task_classes.toml", "frontier.toml", "overrides.toml")
HOURS_PER_FTE_QUARTER = Decimal("487.5")  # G-8 item 26: 1,950 working hours a year
MAX_HOURS = 92 * 24  # the hours in the longest quarter: any setting above is impossible


def load_frontier_settings(path: Path) -> tuple[Decimal, dict[str, float] | None]:
    """`frontier.toml` (G-8 items 26 and 29), optional: `hours_per_fte_quarter`, default 487.5,
    and a `[limits]` table of T3(1)'s u_v by service class. With no file, the defaults and no
    limits, so every pool is outside the validated region."""
    if not path.exists():
        return HOURS_PER_FTE_QUARTER, None
    data = _toml(path)
    hours, limits = data.get("hours_per_fte_quarter", HOURS_PER_FTE_QUARTER), data.get("limits")
    problems = [Problem(path.name, key, "not a frontier setting")
                for key in sorted(set(data) - {"hours_per_fte_quarter", "limits"})]  # fmt: skip
    number = not isinstance(hours, bool) and isinstance(hours, (int, float, Decimal))
    if not (number and 0 < hours <= MAX_HOURS):  # no float() call: a huge int cannot overflow
        problems.append(Problem(path.name, "hours_per_fte_quarter",
                                f"must be a number above 0 and at most {MAX_HOURS}"))  # fmt: skip
    if limits is not None and not (
        isinstance(limits, dict)
        and set(limits) <= {"exponential", "lognormal"}
        and all(isinstance(v, float) and 0 < v < 1 for v in limits.values())
    ):
        problems.append(Problem(path.name, "limits", "maps exponential or lognormal to a u_v "
                                "between 0 and 1"))  # fmt: skip
    if problems:
        raise InputRefused(problems)
    return Decimal(str(hours)), (dict(limits) if limits is not None else None)


def load_task_map(path: Path) -> dict[str, str]:
    """`task_classes.toml`: a `[work_streams]` table from work stream to task class."""
    return _task_file(path)[0]


def load_reviewed(path: Path) -> frozenset[str]:
    """`task_classes.toml`'s optional `reviewed_by_people` work streams (G-8 item 16)."""
    return _task_file(path)[1]


def load_vocabulary(path: Path) -> Vocabulary:
    """`task_classes.toml`'s optional `[classes]` and `[owner_roles]` tables: the deployment's own
    task classes and owner roles (A-0006 Change 7, `bindline.cards.classes`)."""
    return _task_file(path)[2]


def _task_file(path: Path) -> tuple[dict[str, str], frozenset[str], Vocabulary]:
    data = _toml(path)
    table, reviewed = data.get("work_streams"), data.get("reviewed_by_people", [])
    optional = {"reviewed_by_people", "classes", "owner_roles"}
    if not set(data) - optional == {"work_streams"} or not isinstance(table, dict):
        raise InputRefused([Problem(path.name, "", "needs exactly one [work_streams] table")])
    vocab, bad = classes.vocabulary(data)
    declared = vocab.classes
    problems = [Problem(path.name, key, reason) for key, reason in bad]
    where = "vocab/task_class.yaml or the [classes] table"
    problems += [
        Problem(path.name, stream, f"{task!r} is not a task class in {where}")
        for stream, task in table.items()
        if not isinstance(task, str) or (task not in FROZEN_CLASSES and task not in declared)
    ]
    if not isinstance(reviewed, list):
        problems.append(Problem(path.name, "reviewed_by_people", "must be a list"))
        reviewed = []
    problems += [
        Problem(path.name, "reviewed_by_people", f"{name!r} is not one of its work streams")
        for name in reviewed
        if not isinstance(name, str) or name not in table
    ]
    if len({str(n) for n in reviewed}) < len(reviewed):
        problems.append(Problem(path.name, "reviewed_by_people", "a work stream is repeated"))
    if problems:
        raise InputRefused(problems)
    return dict(table), frozenset(reviewed), vocab


def _fixture(folder: Path, name: object) -> Path | None:
    """The fixture's resolved path if it is a `.csv` file inside `folder`, else None."""
    if not isinstance(name, str):
        return None
    try:
        path = (folder / name).resolve(strict=True)
        inside = path.is_relative_to(folder.resolve()) and path.is_file()
    except (OSError, ValueError, RuntimeError):
        return None
    return path if inside and path.suffix == ".csv" else None


def _rule(
    name: str, index: int, raw: dict[str, Any], folder: Path, owners: frozenset[str]
) -> tuple[Rule | None, list[Problem]]:
    where = f"rule {index + 1}"
    problems = [Problem(name, where, f"{one_line(key, 40)} is not a rule field")
                for key in set(raw) - RULE_KEYS]  # fmt: skip
    problems += [Problem(name, where, f"missing {key}") for key in RULE_KEYS - set(raw)]
    if problems:
        return None, problems
    names = raw["fixtures"] if isinstance(raw["fixtures"], list) else []
    inside = [p for p in (_fixture(folder, f) for f in names) if p is not None]
    checks = {
        "id": isinstance(raw["id"], str) and RULE_ID.fullmatch(raw["id"]) is not None,
        "owner": isinstance(raw["owner"], str)
        and (raw["owner"] in FROZEN_OWNERS or raw["owner"] in owners),
        "severity": raw["severity"] in SEVERITIES,
        "check": raw["check"] in CHECKS,
        "params": isinstance(raw["params"], dict),
        "statement": isinstance(raw["statement"], str) and bool(raw["statement"].strip()),
        "citation": isinstance(raw["citation"], str) and bool(raw["citation"].strip()),
        "fixtures": isinstance(raw["fixtures"], list)
        and len(raw["fixtures"]) == 2  # noqa: PLR2004 - a passing and a failing fixture
        and len(set(inside)) == len(inside)
        and len(inside) == len(names),
    }
    problems = [Problem(name, where, f"bad {key}") for key, ok in checks.items() if not ok]
    if problems:
        return None, problems
    fields = {key: raw[key] for key in ("owner", "statement", "citation", "severity", "check")}
    return Rule(id=raw["id"], params=dict(raw["params"]), **fields), []


def load_rules(folder: Path, owners: frozenset[str] = frozenset()) -> list[Rule]:
    """Every `*.toml` rules file in `folder` except the task-class map: `[[rule]]` entries. A
    rule's owner is a role in `vocab/owner_role.yaml` or one of `owners`, the declared roles."""
    problems: list[Problem] = []
    rules: list[Rule] = []
    for path in sorted(p for p in folder.glob("*.toml")
                       if p.name not in NOT_RULES and not p.name.startswith(".")):  # fmt: skip
        try:
            data = _toml(path)
        except InputRefused as refused:
            problems += refused.problems
            continue
        entries = data.get("rule")
        if set(data) != {"rule"} or not isinstance(entries, list):
            problems.append(Problem(path.name, "", "needs [[rule]] entries and nothing else"))
            continue
        for index, raw in enumerate(entries):
            if not isinstance(raw, dict):
                problems.append(Problem(path.name, f"rule {index + 1}", "not a [[rule]] table"))
                continue
            rule, found = _rule(path.name, index, raw, folder, owners)
            problems += found
            rules += [rule] if rule else []
    ids = [rule.id for rule in rules]
    problems += [
        Problem("rules", rid, "repeated rule id") for rid in set(ids) if ids.count(rid) > 1
    ]
    if not folder.is_dir():
        problems.append(Problem(str(folder), "", "no such rules folder"))
    elif not rules and not problems:
        problems.append(
            Problem(str(folder), "", "no rules: a gate with no rules passes everything")
        )
    if problems:
        raise InputRefused(problems)
    return sorted(rules, key=lambda rule: rule.id)
