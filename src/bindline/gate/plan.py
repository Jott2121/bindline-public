"""The plan file and its refusals (`docs/gate/design.md`, G-1).

`parse_plan` reads one plan CSV and returns its rows, or raises `PlanRefused` listing every
malformed row and column: the gate never evaluates part of a plan (invariant vii). The checks
here need the plan alone; refusals that need the card registry or the task-class map (an unknown
card id, an unmapped work stream) are made where those files are read.

Claim columns (`claim_owner`, `claim_type`, `card_ids`, `saved_in`, `demand_basis`) are filled
exactly on claims, the `cell` rows with `claimed_saving > 0`, and are empty on every other row.
"""

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import get_args

from bindline.cards.model import OwnerRole
from bindline.cards.text import one_line

REQUIRED = (
    "row_type", "bu", "region", "work_stream", "job_family", "quarter", "headcount", "unit",
    "baseline", "claimed_saving", "claim_owner", "claim_type", "card_ids",
)  # fmt: skip
OPTIONAL = ("saved_in", "demand_basis", "reviewer_pool", "planned_reviewer_fte", "agent_volume")
CLAIM_COLUMNS = ("claim_owner", "claim_type", "card_ids", "saved_in", "demand_basis")
POOL = ("reviewer_pool", "planned_reviewer_fte", "agent_volume")
CLAIM_TYPES = (
    "hours-capacity", "fte-reduction", "backfill-avoidance", "cost-only", "capability-equivalence",
)  # fmt: skip
NEEDS_DEMAND_BASIS = ("fte-reduction", "backfill-avoidance")  # ADR-0002
OWNERS = frozenset(get_args(OwnerRole))
CODE = re.compile(r"[A-Za-z0-9._-]{1,40}", re.ASCII)
STAR = re.compile(r"\*", re.ASCII)
QUARTER = re.compile(r"\d{4}-Q[1-4]", re.ASCII)
COUNT = re.compile(r"\d{1,9}", re.ASCII)
AMOUNT = re.compile(r"\d{1,12}(\.\d{1,6})?", re.ASCII)
CARD = re.compile(r"C-\d{4}", re.ASCII)
CARDS = re.compile(r"C-\d{4}(;C-\d{4})*", re.ASCII)
CELL = re.compile(r"[A-Za-z0-9._-]{1,40}(/[A-Za-z0-9._-]{1,40}){3}", re.ASCII)
UNIT = re.compile(
    r"FTE|hours|[A-Z]{3}", re.ASCII
)  # FTE, hours, or three capitals, e.g. USD: a currency code, not checked against ISO 4217

CellKey = tuple[str, ...]


@dataclass(frozen=True)
class Refusal:
    """One reason the plan is refused: the CSV line (the header is line 1) and the column."""

    line: int
    column: str
    reason: str

    def __str__(self) -> str:
        """Cut like a rules refusal, so a long header or cell cannot flood the output (#237 m-2)."""
        column = one_line(self.column, 80) or "-"  # a header cell may hold a newline (#238 m-3)
        return f"REFUSE line {self.line} column {column}: {one_line(self.reason, 500)}"


class PlanRefused(Exception):  # noqa: N818 - the gate's name for the outcome (exit 30)
    def __init__(self, refusals: list[Refusal]) -> None:
        self.refusals = sorted(set(refusals), key=lambda r: (r.line, r.column, r.reason))
        super().__init__("\n".join(dict.fromkeys(map(str, self.refusals))))  # once each (#237 m-5)


@dataclass(frozen=True)
class Row:
    line: int
    row_type: str
    key: CellKey  # bu, region, work_stream, job_family
    quarter: str
    headcount: int
    unit: str
    baseline: Decimal
    claimed_saving: Decimal
    saved_in: CellKey  # the row's own key unless the claim names another cell
    claim_owner: str
    claim_type: str
    card_ids: tuple[str, ...]
    demand_basis: str
    reviewer_pool: str
    planned_reviewer_fte: Decimal | None
    agent_volume: Decimal | None

    @property
    def is_claim(self) -> bool:
        return self.row_type == "cell" and self.claimed_saving > 0


@dataclass(frozen=True)
class Plan:
    unit: str
    rows: tuple[Row, ...]


def _row(line: int, raw: dict[str, str], out: list[Refusal], owners: frozenset[str]) -> Row | None:
    """One row, or None after appending a refusal for each bad value."""
    before = len(out)

    def value(column: str, pattern: re.Pattern[str], *, optional: bool = False) -> str:
        text = raw.get(column) or ""
        if not (optional and text == "") and not pattern.fullmatch(text):
            out.append(Refusal(line, column, f"{text!r} does not match {pattern.pattern}"))
        return text

    row_type = raw["row_type"]
    if row_type not in ("cell", "bu_total"):
        out.append(Refusal(line, "row_type", f"{row_type!r} is not cell or bu_total"))
    total = row_type == "bu_total"
    parts = (value(c, STAR if total else CODE) for c in ("region", "work_stream", "job_family"))
    key = (value("bu", CODE), *parts)
    numbers = {c: value(c, AMOUNT) for c in ("baseline", "claimed_saving")}
    claim = not total and AMOUNT.fullmatch(numbers["claimed_saving"]) is not None
    claim = claim and Decimal(numbers["claimed_saving"]) > 0
    fields = {c: raw.get(c) or "" for c in CLAIM_COLUMNS}
    if claim:
        if fields["claim_owner"] not in OWNERS | owners:
            out.append(Refusal(line, "claim_owner", "not a role in vocab/owner_role.yaml or the "
                                                    "rules folder's [owner_roles]"))  # fmt: skip
        if fields["claim_type"] not in CLAIM_TYPES:
            out.append(Refusal(line, "claim_type", "not a claim type (ADR-0002)"))
        if value("card_ids", CARDS) and len(set(ids := fields["card_ids"].split(";"))) < len(ids):
            out.append(Refusal(line, "card_ids", "a card id is repeated"))
        needs_basis = fields["claim_type"] in NEEDS_DEMAND_BASIS
        value("demand_basis", CARD, optional=not needs_basis)
        value("saved_in", CELL, optional=True)
    elif AMOUNT.fullmatch(numbers["claimed_saving"]):  # else the bad amount is the one refusal
        out += [Refusal(line, c, "filled, but not a claim") for c in fields if fields[c]]
    pool = [raw.get(c) or "" for c in POOL]
    if any(pool) and (total or not all(pool)):
        out.append(Refusal(line, "reviewer_pool", "pool columns: all three on a cell, or none"))
    value("reviewer_pool", CODE, optional=True)
    fte, volume = (value(c, AMOUNT, optional=True) for c in POOL[1:])
    if AMOUNT.fullmatch(fte) and Decimal(fte) == 0:
        out.append(Refusal(line, "planned_reviewer_fte", "a pool has reviewers (G-8 item 18)"))
    quarter, count, unit = value("quarter", QUARTER), value("headcount", COUNT), value("unit", UNIT)
    if len(out) > before:
        return None
    saved_in = tuple(fields["saved_in"].split("/")) if fields["saved_in"] else key
    return Row(
        line, row_type, key, quarter, int(count), unit, Decimal(numbers["baseline"]),
        Decimal(numbers["claimed_saving"]), saved_in, fields["claim_owner"],
        fields["claim_type"], tuple(fields["card_ids"].split(";")) if claim else (),
        fields["demand_basis"], pool[0], Decimal(fte) if fte else None,
        Decimal(volume) if volume else None,
    )  # fmt: skip


def _whole_plan(rows: list[Row], out: list[Refusal]) -> None:
    """Refusals that need more than one row: units, repeated keys, `saved_in` targets, and a
    claim larger than its `saved_in` cell's baseline (or, under FTE, its headcount)."""
    if len({row.unit for row in rows}) > 1:
        out += [Refusal(row.line, "unit", "a plan has one unit") for row in rows]
    seen = Counter((row.row_type, row.key, row.quarter) for row in rows)
    out += [
        Refusal(row.line, "bu", f"repeated {row.row_type} key {'/'.join(row.key)} {row.quarter}")
        for row in rows
        if seen[row.row_type, row.key, row.quarter] > 1
    ]
    columns = ("bu", "region", "work_stream", "job_family", "reviewer_pool")
    for index, column in enumerate(columns):
        codes = [(*row.key, row.reviewer_pool)[index] for row in rows]
        spellings: dict[str, set[str]] = {}
        for code in codes:
            spellings.setdefault(code.casefold(), set()).add(code)
        out += [
            Refusal(row.line, column, f"{code!r} differs from another code only by case")
            for row, code in zip(rows, codes, strict=True)
            if len(spellings[code.casefold()]) > 1
        ]
    # A repeated cell key keeps its last row here; the plan is refused for the repeat above, so
    # only the bound's text depends on row order (Fable on #248, m-2).
    cells = {(row.key, row.quarter): row for row in rows if row.row_type == "cell"}
    fte = {row.unit for row in rows} == {"FTE"}
    for row in rows:
        if not row.is_claim:
            continue
        if (target := cells.get((row.saved_in, row.quarter))) is None:
            out.append(Refusal(row.line, "saved_in", "names no cell row of this quarter"))
            continue
        # Per claim, never summed: two claims on one cell are G-03's to block (R-2, F-2).
        if row.claimed_saving > target.baseline:
            reason = f"more than the baseline {target.baseline} of its saved_in cell"
            out.append(Refusal(row.line, "claimed_saving", reason))
        if fte and row.claimed_saving > target.headcount:
            reason = f"more than the headcount {target.headcount} of its saved_in cell"
            out.append(Refusal(row.line, "claimed_saving", reason))


def parse_plan(data: bytes, owners: frozenset[str] = frozenset()) -> Plan:
    """The plan in `data` (UTF-8 CSV with a header row), or `PlanRefused`; a file the CSV
    reader cannot parse (an oversized field, for one) is a refusal, never a crash. A claim's
    owner is a role in `vocab/owner_role.yaml` or one of `owners`, the rules folder's declared
    roles (`bindline.cards.classes`)."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PlanRefused([Refusal(0, "", f"not UTF-8 ({exc.reason})")]) from None
    try:
        return _parse(text, owners)
    except csv.Error as exc:
        raise PlanRefused([Refusal(0, "", f"not a readable CSV file ({exc})")]) from None


def _parse(text: str, owners: frozenset[str]) -> Plan:
    reader = csv.DictReader(io.StringIO(text, newline=""))
    header = list(reader.fieldnames or [])
    out = [Refusal(1, c, "unknown column") for c in header if c not in REQUIRED + OPTIONAL]
    out += [Refusal(1, c, "missing column") for c in REQUIRED if c not in header]
    out += [Refusal(1, c, "repeated column") for c in header if header.count(c) > 1]
    if out:
        raise PlanRefused(out)
    rows = []
    for raw in reader:
        if None in raw or None in raw.values():
            out.append(Refusal(reader.line_num, "", "wrong number of fields"))
        elif (row := _row(reader.line_num, raw, out, owners)) is not None:
            rows.append(row)
    if not rows and not out:
        out.append(Refusal(1, "", "no rows"))
    _whole_plan(rows, out)
    if out:
        raise PlanRefused(out)
    return Plan(rows[0].unit, tuple(rows))
