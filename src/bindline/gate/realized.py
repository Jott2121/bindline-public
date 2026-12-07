"""`bindline realized`: claimed against realized savings, per claim and per quarter, BU and owner.

The plan is the one the gate checked. The actuals file is a CSV the organization fills in after
the quarter, one row per cell where a saving was realized:

    bu,region,work_stream,job_family,quarter,unit,realized_saving

Its unit must be the plan's: FTE, hours or a currency code, never converted. A claim's realized
saving is the actuals row for the cell its saving lands in (`saved_in`) and its quarter. Two
claims on one cell and quarter cannot be told apart (the gate blocks them as G-03), so both are
`ambiguous`: neither gets the figure, which each still shows as `cell_realized`. The quarter is
part of the key throughout. An actuals row that matches no claim is `unclaimed` when the plan has
that cell in that quarter, a saving no plan line asked for, and `not_in_plan` when it does not,
which is usually a typo in a code; a cell the plan has only in another quarter is `not_in_plan`.
Neither is added to a claim.

Outputs, in `--out`: `realized.csv`, one line per claim and per unclaimed row, and
`realized_summary.csv`, claimed and realized totals by quarter, BU and owner. The summary gives two
shares: `share_of_reported`, realized over the claimed savings that have actuals, so a cell not
yet reported does not read as a miss; and `realized_of_claimed`, realized over everything claimed,
whose realized leaves out an ambiguous cell's figure, as no claim gets it. It counts met, short,
missing and ambiguous claims, since a total nets one cell's over-delivery against another's
shortfall. It has no count of claims with actuals: that is met plus short. Nothing here judges
evidence: that is `bindline check`'s job. Exit 0, 30 on a refused input, 2 on a usage error.
"""

import argparse
import csv
import io
import sys
from collections import defaultdict
from collections.abc import Sequence
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

from bindline.cards import classes
from bindline.cards.text import say
from bindline.gate.plan import (
    AMOUNT,
    CODE,
    QUARTER,
    UNIT,
    CellKey,
    Plan,
    PlanRefused,
    Refusal,
    parse_plan,
)

COLUMNS = ["bu", "region", "work_stream", "job_family", "quarter", "unit", "realized_saving"]
PER_CLAIM = ["bu", "region", "work_stream", "job_family", "quarter", "claim_cell", "claim_owner",
             "unit", "claimed", "realized", "cell_realized", "realized_share", "status",
             "plan_line"]  # fmt: skip
SUMMARY = ["quarter", "bu", "claim_owner", "unit", "claimed", "claimed_with_actuals", "realized",
           "share_of_reported", "realized_of_claimed", "claims", "met", "short", "missing",
           "ambiguous"]  # fmt: skip
STATUSES = ("met", "short", "missing", "ambiguous")
PLACE = Decimal("0.0001")
Key = tuple[CellKey, str]  # saved_in cell, quarter


def read_actuals(data: bytes, unit: str) -> dict[Key, tuple[int, Decimal]]:
    """Each actuals row by cell and quarter, with its line, or `PlanRefused`."""
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""))
        header = list(reader.fieldnames or [])
        rows = [(reader.line_num, row) for row in reader]
    except (UnicodeDecodeError, csv.Error) as exc:
        raise PlanRefused([Refusal(0, "", f"actuals: not a readable UTF-8 CSV ({exc})")]) from None
    if header != COLUMNS:
        raise PlanRefused([Refusal(1, "", f"actuals: the header must be {','.join(COLUMNS)}")])
    out: dict[Key, tuple[int, Decimal]] = {}
    bad: list[Refusal] = []
    for line, row in rows:
        if None in row or None in row.values():
            bad.append(Refusal(line, "", "actuals: wrong number of fields"))
            continue
        bad += [Refusal(line, c, f"actuals: {row[c]!r} is not a code")
                for c in COLUMNS[:4] if not CODE.fullmatch(row[c])]  # fmt: skip
        if not QUARTER.fullmatch(row["quarter"]):
            bad.append(Refusal(line, "quarter", "actuals: not YYYY-Qn"))
        if not UNIT.fullmatch(row["unit"]) or row["unit"] != unit:
            bad.append(Refusal(line, "unit", f"actuals: the unit must be the plan's, {unit}"))
        if not AMOUNT.fullmatch(row["realized_saving"]):
            bad.append(Refusal(line, "realized_saving", "actuals: not an amount, at least 0"))
        key = (tuple(row[c] for c in COLUMNS[:4]), row["quarter"])
        if key in out:
            bad.append(Refusal(line, "", f"actuals: repeats line {out[key][0]}'s cell and quarter"))
        elif not bad or bad[-1].line != line:
            out[key] = (line, Decimal(row["realized_saving"]))
    if bad:
        raise PlanRefused(bad)
    return out


def share(realized: Decimal, claimed: Decimal) -> str:
    return str((realized / claimed).quantize(PLACE, ROUND_HALF_EVEN)) if claimed else ""


def compare(plan: Plan, actuals: dict[Key, tuple[int, Decimal]]) -> tuple[bytes, bytes]:
    """`realized.csv` and `realized_summary.csv`."""
    claims = [r for r in plan.rows if r.is_claim]
    cells = {(r.key, r.quarter) for r in plan.rows if r.row_type == "cell"}
    per_key: dict[Key, int] = defaultdict(int)
    for row in claims:
        per_key[row.saved_in, row.quarter] += 1
    lines: list[list[str]] = []
    sums: dict[tuple[str, str, str], dict[str, Decimal]] = {}
    for row in claims:
        key = (row.saved_in, row.quarter)
        found = actuals.get(key)
        cell = "" if found is None else str(found[1])  # the cell's figure, ambiguous or not
        if per_key[key] > 1:
            status, realized = "ambiguous", None
        elif found is None:
            status, realized = "missing", None
        else:
            realized = found[1]
            status = "met" if realized >= row.claimed_saving else "short"
        group = (row.quarter, row.saved_in[0], row.claim_owner)
        total = sums.setdefault(group, defaultdict(Decimal))
        total["claimed"] += row.claimed_saving
        total["claims"] += 1
        total[status] += 1
        if realized is not None:
            total["matched"] += row.claimed_saving
            total["realized"] += realized
        lines.append([*row.saved_in, row.quarter, "/".join(row.key), row.claim_owner, plan.unit,
                      str(row.claimed_saving), "" if realized is None else str(realized), cell,
                      "" if realized is None else share(realized, row.claimed_saving), status,
                      str(row.line)])  # fmt: skip
    for key, (_line, value) in sorted(actuals.items()):
        if key not in per_key:  # a plan cell with no claim, or a cell the plan does not have
            status = "unclaimed" if key in cells else "not_in_plan"
            lines.append([*key[0], key[1], "", "", plan.unit, "", str(value), str(value), "",
                          status, ""])  # fmt: skip
    lines.sort(key=lambda x: (x[4], x[0], x[1], x[2], x[3], x[5]))
    summary = []
    for (quarter, bu, owner), t in sorted(sums.items()):
        reported = share(t["realized"], t["matched"]) if t["matched"] else ""
        summary.append([quarter, bu, owner, plan.unit, str(t["claimed"]), str(t["matched"]),
                        str(t["realized"]), reported, share(t["realized"], t["claimed"]),
                        str(t["claims"]), *(str(t[k]) for k in STATUSES)])  # fmt: skip
    return _csv(PER_CLAIM, lines), _csv(SUMMARY, summary)


def _csv(header: Sequence[str], rows: Sequence[Sequence[str]]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("plan", type=Path, help="the plan CSV the gate checked")
    parser.add_argument("--actuals", type=Path, required=True, help="the realized savings CSV")
    parser.add_argument("--task-classes", type=Path, help="the rules folder's task_classes.toml")
    parser.add_argument("--out", type=Path, required=True, help="output folder")


def run(plan: Path, actuals: Path, task_classes: Path | None, out: Path) -> int:
    """Write the two CSVs; 0, 30 on a refused input, 2 on a usage error."""
    try:
        owners = classes.load(task_classes).owners if task_classes else frozenset()
    except ValueError as exc:
        sys.stdout.write(say(f"usage: --task-classes: {exc}"))
        return 2
    try:
        parsed = parse_plan(plan.read_bytes(), owners)
        tables = compare(parsed, read_actuals(actuals.read_bytes(), parsed.unit))
    except PlanRefused as refused:
        sys.stdout.write(f"{refused}\n")
        return 30
    except OSError as exc:
        sys.stdout.write(say(f"REFUSE {exc.filename}: cannot read ({type(exc).__name__})"))
        return 30
    try:
        out.mkdir(parents=True, exist_ok=True)
        for name, data in zip(("realized.csv", "realized_summary.csv"), tables, strict=True):
            (out / f".{name}.tmp").write_bytes(data)
            (out / f".{name}.tmp").replace(out / name)
    except OSError as exc:
        sys.stdout.write(say(f"usage: cannot write --out {out} ({type(exc).__name__})"))
        return 2
    sys.stdout.write(say(f"realized: outputs in {out}"))
    return 0
