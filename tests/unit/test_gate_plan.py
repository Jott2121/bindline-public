"""Tests for src/bindline/gate/plan.py, IDs GP-01..GP-14 (`docs/gate/design.md`, G-1, G-5 vii).

The plans are hand-written synthetic fixtures; no test uses a seed of T5 or T6 (design G-6).
"""

import csv
import io
from decimal import Decimal

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from bindline.gate.plan import OPTIONAL, REQUIRED, PlanRefused, parse_plan

HEADER = list(REQUIRED + OPTIONAL)
BASE = [
    # row_type, bu, region, work_stream, job_family, quarter, headcount, unit, baseline, saving,
    # owner, claim_type, card_ids, saved_in, demand_basis, pool, fte, volume
    ["bu_total", "BU1", "*", "*", "*", "2027-Q1", "30", "FTE", "30", "2.5"] + [""] * 8,
    ["cell", "BU1", "EU", "claims-intake", "analyst", "2027-Q1", "20", "FTE", "20", "2.0",
     "BU-OPS", "hours-capacity", "C-0001", "", "", "pool-a", "1.5", "120"],
    ["cell", "BU1", "EU", "claims-intake", "lead", "2027-Q1", "10", "FTE", "10", "0"] + [""] * 8,
    ["bu_total", "PLAT", "*", "*", "*", "2027-Q1", "12", "FTE", "12", "0.5"] + [""] * 8,
    ["cell", "PLAT", "US", "platform", "engineer", "2027-Q1", "12", "FTE", "12", "0.5",
     "PLATFORM", "fte-reduction", "C-0002;C-0003", "BU1/EU/claims-intake/lead", "C-0004",
     "", "", ""],
]  # fmt: skip


def render(rows: list[list[str]], header: list[str] = HEADER) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def refusals(data: bytes) -> set[tuple[int, str]]:
    with pytest.raises(PlanRefused) as refused:
        parse_plan(data)
    return {(r.line, r.column) for r in refused.value.refusals}


def edited(line: int, column: str, value: str) -> bytes:
    rows = [list(r) for r in BASE]
    rows[line - 2][HEADER.index(column)] = value
    return render(rows)


def test_gp01_a_valid_plan_parses_exactly() -> None:
    plan = parse_plan(render(BASE))
    assert plan.unit == "FTE"
    assert [r.line for r in plan.rows] == [2, 3, 4, 5, 6]
    claim = plan.rows[1]
    assert claim.is_claim
    assert claim.claimed_saving == Decimal("2.0")
    assert claim.saved_in == ("BU1", "EU", "claims-intake", "analyst")
    assert claim.planned_reviewer_fte == Decimal("1.5")
    platform = plan.rows[4]
    assert platform.saved_in == ("BU1", "EU", "claims-intake", "lead")
    assert platform.card_ids == ("C-0002", "C-0003")
    assert not plan.rows[2].is_claim
    assert plan.rows[2].card_ids == ()
    assert parse_plan(b"\xef\xbb\xbf" + render(BASE)) == plan  # an Excel BOM is accepted


@pytest.mark.parametrize(
    ("line", "column", "value"),
    [
        (2, "row_type", "total"),
        (2, "region", "EU"),  # a bu_total row's parts are *
        (3, "bu", "B U1"),
        (3, "quarter", "2027-Q5"),
        (3, "headcount", "-1"),
        (3, "baseline", "1e3"),  # no exponents: decimals are written out
        (3, "claim_owner", "Jane Smith"),  # T6 class 8: free-text owner
        (3, "claim_type", "headcount-cut"),
        (3, "card_ids", ""),
        (3, "card_ids", "C-1;"),
        (3, "saved_in", "BU1/EU"),
        (6, "demand_basis", ""),  # fte-reduction needs a demand basis (ADR-0002)
        (4, "claim_owner", "BU-OPS"),  # claim columns on a row that is not a claim
        (3, "reviewer_pool", ""),  # pool columns: all three or none, reported on reviewer_pool
        (3, "unit", "hours"),  # one unit per plan
        (3, "quarter", "\uff12\uff10\uff12\uff17-Q1"),  # full-width digits: Fable B-1 on #70
        (3, "claimed_saving", "\uff11.5"),
        (3, "headcount", "\u0663\u0660"),  # Arabic-Indic digits
        (6, "card_ids", "C-0002;C-0002"),
    ],
)
def test_gp02_each_bad_value_is_refused_naming_its_line_and_column(
    line: int, column: str, value: str
) -> None:
    assert (line, column) in refusals(edited(line, column, value))


def test_gp03_plan_level_refusals() -> None:
    repeated = render([*BASE, BASE[2]])
    assert {(4, "bu"), (7, "bu")} <= refusals(repeated)
    two_totals = render([*BASE, BASE[0]])
    assert {(2, "bu"), (7, "bu")} <= refusals(two_totals)  # Fable #67 m-4
    assert (6, "saved_in") in refusals(edited(6, "saved_in", "BU1/EU/claims-intake/ghost"))
    other_quarter = edited(4, "quarter", "2027-Q2")
    assert (6, "saved_in") in refusals(other_quarter)


def test_gp04_header_refusals() -> None:
    assert (1, "employee_name") in refusals(render(BASE, [*HEADER[:-1], "employee_name"]))
    without = [r[:-1] for r in BASE]
    assert (1, "card_ids") in refusals(render(without, [h for h in HEADER if h != "card_ids"]))
    assert refusals(render([])) == {(1, "")}
    assert refusals(b"\xff\xfe") == {(0, "")}


def test_gp05_a_short_row_is_refused() -> None:
    assert (3, "") in refusals(render([BASE[0], BASE[1][:5]]))


# A value with "!" in it fits no column's rule, so any one of them is malformed wherever it lands.
BAD = st.text(st.characters(codec="utf-8", exclude_characters="\r\n"), max_size=6).map(
    lambda text: f"{text}!"
)


@seed(1022)  # docs/gate/invariants.md names it (T6)
@settings(max_examples=200, deadline=None)
@given(st.integers(min_value=0, max_value=len(BASE) - 1), st.sampled_from(HEADER), BAD)
def test_gp06_invariant_vii_one_bad_value_refuses_the_whole_plan(
    row: int, column: str, value: str
) -> None:
    """Fail closed (design G-5 vii): any one malformed value refuses the plan and names its line."""
    data = edited(row + 2, column, value)
    with pytest.raises(PlanRefused) as refused:
        parse_plan(data)
    assert any(r.line == row + 2 for r in refused.value.refusals)


def test_gp07_a_bad_amount_is_the_only_refusal_on_its_claim_row() -> None:
    """Fable m-2 on #70: a malformed claimed_saving does not also flag the claim columns."""
    assert {r for r in refusals(edited(3, "claimed_saving", "x")) if r[0] == 3} == {
        (3, "claimed_saving")
    }


def test_gp08_codes_that_differ_only_by_case_are_refused() -> None:
    """Fable m-7 on #70: `BU1` and `bu1` cannot split one BU into two."""
    rows = [list(r) for r in BASE]
    rows[2][1] = "bu1"
    assert (4, "bu") in refusals(render(rows))


def test_gp09_reviewer_pools_that_differ_only_by_case_are_refused() -> None:
    """Fable m-3 on #73."""
    rows = [list(r) for r in BASE]
    rows[2][HEADER.index("reviewer_pool")] = "POOL-A"
    rows[2][HEADER.index("planned_reviewer_fte")] = "1"
    rows[2][HEADER.index("agent_volume")] = "1"
    assert {(3, "reviewer_pool"), (4, "reviewer_pool")} <= refusals(render(rows))


def claimed(saving: str, *, head: str = "20", baseline: str = "20", unit: str = "FTE") -> bytes:
    """BASE with line 3's claim (saved in its own cell) set to `saving`, and that cell's figures."""
    rows = [list(r) for r in BASE]
    for column, value in (("claimed_saving", saving), ("headcount", head), ("baseline", baseline)):
        rows[1][HEADER.index(column)] = value
    for row in rows:
        row[HEADER.index("unit")] = unit
    return render(rows)


def reasons(data: bytes) -> dict[tuple[int, str], set[str]]:
    with pytest.raises(PlanRefused) as refused:
        parse_plan(data)
    found: dict[tuple[int, str], set[str]] = {}
    for r in refused.value.refusals:
        found.setdefault((r.line, r.column), set()).add(r.reason)
    return found


def test_gp10_r2_a_claim_of_500_fte_on_a_baseline_of_20_is_refused() -> None:
    """R-2 (red-team ledger): it ran with no findings and exit 0. Exit 30 through the CLI is
    GN-14 in test_gate_run.py."""
    assert reasons(claimed("500")) == {
        (3, "claimed_saving"): {
            "more than the baseline 20 of its saved_in cell",
            "more than the headcount 20 of its saved_in cell",
        }
    }
    assert reasons(claimed("20.5", baseline="20.0", head="25")) == {
        (3, "claimed_saving"): {"more than the baseline 20.0 of its saved_in cell"}
    }  # the baseline as the plan wrote it


def test_gp11_the_headcount_bounds_a_claim_under_fte_only() -> None:
    assert reasons(claimed("12", head="10", baseline="40")) == {
        (3, "claimed_saving"): {"more than the headcount 10 of its saved_in cell"}
    }
    assert parse_plan(claimed("12", head="10", baseline="40", unit="hours")).unit == "hours"
    assert reasons(claimed("50", head="10", baseline="40", unit="hours")) == {
        (3, "claimed_saving"): {"more than the baseline 40 of its saved_in cell"}
    }  # the baseline bounds a claim in every unit (Fable on #248, B-1)


def test_gp12_a_claim_equal_to_its_cells_baseline_and_headcount_is_accepted() -> None:
    plan = parse_plan(claimed("20"))
    assert plan.rows[1].claimed_saving == Decimal("20")
    assert parse_plan(claimed("20.000", baseline="20")).rows[1].is_claim


def test_gp13_two_claims_of_15_on_one_cell_of_20_are_not_refused() -> None:
    """Per claim only: the sum is G-03's to block (F-2), never a refusal."""
    rows = [list(r) for r in BASE]
    rows[1][HEADER.index("claimed_saving")] = "15"
    rows[4][HEADER.index("claimed_saving")] = "15"
    rows[4][HEADER.index("saved_in")] = "BU1/EU/claims-intake/analyst"
    claims = [r for r in parse_plan(render(rows)).rows if r.is_claim]
    assert [(r.claimed_saving, r.saved_in[-1]) for r in claims] == [(Decimal(15), "analyst")] * 2


def test_gp14_a_claim_on_a_zero_headcount_cell_is_refused_under_fte() -> None:
    """Under FTE, G-07 never sees a claim on an empty cell: it is refused first."""
    rows = [list(r) for r in BASE]
    rows[2][HEADER.index("headcount")] = "0"
    assert reasons(render(rows)) == {
        (6, "claimed_saving"): {"more than the headcount 0 of its saved_in cell"}
    }
