"""Tests for src/bindline/gate/checks.py, IDs GC-01..GC-14 (`docs/gate/design.md`, G-3).

Cards are the committed synthetic examples: C-0001 LAB `recon.faulted` (live 2026-10-20 to
2027-01-18), C-0002 FIELD-OSS `oss.pr-review`, C-0003 PRIOR `ticket.triage`. No T5 or T6 seed.
"""

import csv
import io
from datetime import UTC, datetime
from pathlib import Path

import pytest

from bindline.cards.model import Event
from bindline.gate.checks import Context, cross_check, evaluate
from bindline.gate.plan import OPTIONAL, REQUIRED, parse_plan
from bindline.gate.registry import InputRefused, Rule, load_cards

CARDS = load_cards(Path(__file__).resolve().parents[2] / "examples" / "cards")
MAP = {"intake": "recon.faulted", "triage": "ticket.triage", "review": "oss.pr-review"}
AS_OF = datetime(2026, 11, 1, tzinfo=UTC)
HEADER = list(REQUIRED + OPTIONAL)


def cell(bu: str, ws: str, jf: str, head: int, saving: str = "0", **claim: str) -> list[str]:
    row = dict.fromkeys(HEADER, "")
    row |= {"row_type": "cell", "bu": bu, "region": "EU", "work_stream": ws, "job_family": jf,
            "quarter": "2027-Q1", "headcount": str(head), "unit": "FTE", "baseline": str(head),
            "claimed_saving": saving}  # fmt: skip
    if saving != "0":
        row |= {"claim_owner": "BU-OPS", "claim_type": "hours-capacity", "card_ids": "C-0001"}
    return [(row | claim)[h] for h in HEADER]


def total(bu: str, head: int, saving: str) -> list[str]:
    row = dict.fromkeys(HEADER, "") | {"row_type": "bu_total", "bu": bu, "region": "*",
          "work_stream": "*", "job_family": "*", "quarter": "2027-Q1", "headcount": str(head),
          "unit": "FTE", "baseline": str(head), "claimed_saving": saving}  # fmt: skip
    return [row[h] for h in HEADER]


def ctx(rows: list[list[str]], as_of: datetime = AS_OF) -> Context:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([HEADER, *rows])
    return Context(parse_plan(out.getvalue().encode()), CARDS, {}, MAP, as_of)


def rule(check: str, severity: str = "BLOCK") -> Rule:
    return Rule(f"R-TEST-{len(check):02d}", "FPA", "test", "test", severity, check, {})


CLEAN = [total("BU1", 30, "3"), cell("BU1", "intake", "analyst", 20, "3"),
         cell("BU1", "intake", "lead", 10)]  # fmt: skip
ALL = [rule(c) for c in ("not_expired", "grade_supports", "single_claim", "conserves")]
ALL += [rule("cell_size_at_least"), rule("demand_basis_graded", "FLAG")]


def cited(found: list) -> set[tuple[str, tuple[int, ...], tuple[str, ...]]]:  # type: ignore[type-arg]
    return {(f.rule.check, tuple(r.line for r in f.rows), f.cards) for f in found}


def test_gc01_a_clean_plan_has_no_findings_and_row_order_does_not_matter() -> None:
    assert evaluate(ctx(CLEAN), ALL) == []
    rows = [cell("BU1", "intake", "analyst", 20, "3"), cell("BU1", "intake", "lead", 4, "1")]
    forward = evaluate(ctx([total("BU1", 24, "4"), *rows]), ALL)
    backward = evaluate(ctx([*rows[::-1], total("BU1", 24, "4")]), ALL)
    key = [(f.rule.id, [(r.key, r.quarter) for r in f.rows], f.cards) for f in forward]
    assert key == [(f.rule.id, [(r.key, r.quarter) for r in f.rows], f.cards) for f in backward]


def test_gc02_g01_an_expired_card_blocks_its_claim() -> None:
    found = evaluate(ctx(CLEAN, datetime(2027, 2, 1, tzinfo=UTC)), [rule("not_expired")])
    assert cited(found) == {("not_expired", (3,), ("C-0001",))}
    events: dict[Event, tuple[datetime, ...]] = {
        "performer_version_change": (datetime(2026, 10, 25, tzinfo=UTC),)
    }
    early = Context(ctx(CLEAN).plan, CARDS, events, MAP, AS_OF)
    assert cited(evaluate(early, [rule("not_expired")])) == {("not_expired", (3,), ("C-0001",))}


def test_gc03_g02_prior_or_field_oss_cannot_carry_a_load_bearing_claim() -> None:
    prior = [total("BU1", 30, "3"), cell("BU1", "triage", "analyst", 20, "3", card_ids="C-0003"),
             cell("BU1", "intake", "lead", 10)]  # fmt: skip
    assert cited(evaluate(ctx(prior), [rule("grade_supports")])) == {
        ("grade_supports", (3,), ("C-0003",))
    }
    oss = [total("BU1", 30, "3"), cell("BU1", "review", "analyst", 20, "3", card_ids="C-0002"),
           cell("BU1", "intake", "lead", 10)]  # fmt: skip
    assert len(evaluate(ctx(oss), [rule("grade_supports")])) == 1
    off_class = [
        total("BU1", 30, "3"),
        cell("BU1", "triage", "analyst", 20, "3"),
        cell("BU1", "intake", "lead", 10),
    ]  # C-0001 is recon.faulted, not ticket.triage
    assert len(evaluate(ctx(off_class), [rule("grade_supports")])) == 1


def test_gc04_g02_a_small_claim_is_not_load_bearing() -> None:
    rows = [total("BU1", 110, "100.04"), cell("BU1", "intake", "analyst", 100, "100"),
            cell("BU1", "triage", "lead", 10, "0.04", card_ids="C-0003")]  # fmt: skip
    assert evaluate(ctx(rows), [rule("grade_supports")]) == []  # 0.04 < 5% of 100.04


def test_gc05_g03_two_claims_on_one_cell_block_both() -> None:
    rows = [total("BU1", 30, "3"), cell("BU1", "intake", "analyst", 20, "2"),
            cell("BU1", "intake", "lead", 10), total("PLAT", 10, "0"),
            cell("PLAT", "intake", "eng", 10, "1", claim_owner="PLATFORM",
                 saved_in="BU1/EU/intake/analyst")]  # fmt: skip
    assert cited(evaluate(ctx(rows), [rule("single_claim")])) == {("single_claim", (3, 6), ())}


def test_gc06_g05_conservation_cites_the_bu_total_row_only() -> None:
    rows = [total("BU1", 31, "3"), *CLEAN[1:]]
    assert cited(evaluate(ctx(rows), [rule("conserves")])) == {("conserves", (2,), ())}
    missing = evaluate(ctx(CLEAN[1:]), [rule("conserves")])
    assert [(f.rows, "no bu_total row for BU1 2027-Q1" in f.reason) for f in missing] == [
        ((), True)
    ]


def test_gc07_g07_a_claim_on_a_sub_floor_cell_blocks_zero_included() -> None:
    for head, unit in ((0, "hours"), (9, "FTE")):  # under FTE a claim on 0 people is refused (G-1)
        rows = [total("BU1", 20 + head, "3"), cell("BU1", "intake", "analyst", 20),
                cell("BU1", "intake", "lead", head, "3", baseline="3")]  # fmt: skip
        rows = [[unit if h == "unit" else v for h, v in zip(HEADER, r, strict=True)] for r in rows]
        assert cited(evaluate(ctx(rows), [rule("cell_size_at_least")])) == {
            ("cell_size_at_least", (4,), ())
        }


def test_gc08_g09_a_prior_demand_basis_flags_a_supported_fte_claim() -> None:
    rows = [total("BU1", 30, "3"),
            cell("BU1", "intake", "analyst", 20, "3", claim_type="fte-reduction",
                 demand_basis="C-0003"), cell("BU1", "intake", "lead", 10)]  # fmt: skip
    (flag,) = evaluate(ctx(rows), [rule("demand_basis_graded", "FLAG")])
    assert (flag.severity, flag.cards) == ("FLAG", ("C-0001", "C-0003"))


def test_gc09_unknown_ids_unmapped_streams_and_unbuilt_checks_are_refused() -> None:
    with pytest.raises(InputRefused):
        cross_check(
            ctx(
                [total("BU1", 20, "1"), cell("BU1", "intake", "a", 20, "1", card_ids="C-9999")]
            ).plan,
            CARDS,
            MAP,
        )
    unmapped = ctx([total("BU1", 20, "0"), cell("BU1", "payroll", "a", 20)])
    with pytest.raises(InputRefused):
        evaluate(unmapped, ALL)
    with pytest.raises(InputRefused):
        evaluate(ctx(CLEAN), [rule("queue_region")])


def test_gc10_g09_only_fte_and_backfill_claims_and_never_a_blocked_one() -> None:
    """Fable B-1 and m-6 on #74: no FLAG on hours-capacity, none on a row G-02 blocked."""
    rule_set = [rule("grade_supports"), rule("demand_basis_graded", "FLAG")]
    hours = [total("BU1", 30, "3"), cell("BU1", "intake", "analyst", 20, "3",
             demand_basis="C-0003"), cell("BU1", "intake", "lead", 10)]  # fmt: skip
    assert evaluate(ctx(hours), rule_set) == []
    blocked = [total("BU1", 30, "3"), cell("BU1", "triage", "analyst", 20, "3", card_ids="C-0003",
               claim_type="fte-reduction", demand_basis="C-0003"),
               cell("BU1", "intake", "lead", 10)]  # fmt: skip
    assert cited(evaluate(ctx(blocked), rule_set)) == {("grade_supports", (3,), ("C-0003",))}


def test_gc11_class_7_g07_two_rows_and_g05_cross_bu() -> None:
    """Fable m-6 on #74."""
    fixtures = load_cards(Path(__file__).resolve().parents[1] / "fixtures" / "cards" / "good")
    unknown = [
        total("BU1", 30, "3"),
        cell("BU1", "intake", "analyst", 20, "3", card_ids="C-0201"),
        cell("BU1", "intake", "lead", 10),
    ]  # declared LAB, version unknown: PRIOR
    plan = ctx(unknown).plan
    found = evaluate(Context(plan, {**CARDS, **fixtures}, {}, MAP, AS_OF), [rule("grade_supports")])
    assert cited(found) == {("grade_supports", (3,), ("C-0201",))}
    small = [total("BU1", 25, "0"), cell("BU1", "intake", "analyst", 20),
             cell("BU1", "intake", "lead", 5), total("PLAT", 10, "1"),
             cell("PLAT", "intake", "eng", 10, "1", claim_owner="PLATFORM",
                  saved_in="BU1/EU/intake/lead")]  # fmt: skip
    assert cited(evaluate(ctx(small), [rule("cell_size_at_least")])) == {
        ("cell_size_at_least", (6, 4), ())
    }
    assert cited(evaluate(ctx(small), [rule("conserves")])) == {
        ("conserves", (2,), ()),
        ("conserves", (5,), ()),
    }  # the claim counts toward BU1, whose total says 0, and not toward PLAT, whose says 1


def test_gc12_rule_parameters_of_the_wrong_type_or_name_are_refused() -> None:
    """Fable m-3 on #74: a bad parameter is exit 30, not a traceback."""
    for check, params in (("cell_size_at_least", {"min_cell": 10.5}),
                          ("cell_size_at_least", {"min_cell": True}),
                          ("grade_supports", {"load_bearing_share": "abc"}),
                          ("grade_supports", {"load_bearing_share": 1.5}),
                          ("conserves", {"weight": 1})):  # fmt: skip
        bad = Rule("R-TEST-01", "FPA", "t", "t", "BLOCK", check, params)
        with pytest.raises(InputRefused):
            evaluate(ctx(CLEAN), [bad])


def test_gc13_g06_a_split_that_dodges_or_a_merge_that_clears_g02_is_flagged() -> None:
    """Each half of triage is 2.5% of a BU line of 100; merged, 5% on a PRIOR card blocks."""
    big = cell("BU1", "intake", "lead", 95, "95")
    split = [total("BU1", 135, "100"), big,
             cell("BU1", "triage", "a", 20, "2.5", card_ids="C-0003"),
             cell("BU1", "triage", "b", 20, "2.5", card_ids="C-0003")]  # fmt: skip
    ((rows, cards, reason),) = [
        (tuple(r.line for r in f.rows), f.cards, f.reason)
        for f in evaluate(ctx(split), [rule("boundary_stable", "FLAG")])
    ]
    assert (rows, cards) == ((4, 5), ())
    assert reason == (  # checkpoint 2, row 9
        "BU1/EU/triage 2027-Q1: each job family's claim passes G-02 alone, but merged into one "
        "cell they block, so the split hides a load-bearing claim"
    )
    (to_clear,) = {f.to_clear for f in evaluate(ctx(split), [rule("boundary_stable", "FLAG")])}
    assert to_clear == ("claim BU1/EU/triage as one cell, or cite a live LAB or FIELD card of "
                        "task class ticket.triage on every job family's claim")  # fmt: skip
    assert evaluate(ctx(split), [rule("grade_supports")]) == []  # neither half is load-bearing
    covered = [total("BU1", 40, "6"), cell("BU1", "intake", "a", 20, "3"),
               cell("BU1", "intake", "b", 20, "3", card_ids="C-0003")]  # fmt: skip
    (found,) = evaluate(ctx(covered), [rule("boundary_stable", "FLAG")])
    assert [r.line for r in found.rows] == [3, 4]
    assert found.reason == (
        "BU1/EU/intake 2027-Q1: at least one job family's claim blocks under G-02 alone, but "
        "merged into one cell they would pass; check that the split is real"
    )
    same = [total("BU1", 40, "6"), cell("BU1", "intake", "a", 20, "3"),
            cell("BU1", "intake", "b", 20, "3")]  # fmt: skip
    assert evaluate(ctx(same), [rule("boundary_stable", "FLAG")]) == []


def test_gc14_g06_refuses_a_load_bearing_share_that_differs_from_g02s() -> None:
    """Jeff's default, 2026-11-01 (Fable m1 on #80): G-06 must judge the G-02 that is configured."""
    g02 = Rule("R-TEST-02", "FPA", "t", "t", "BLOCK", "grade_supports", {"load_bearing_share": 0.1})
    g06 = Rule("R-TEST-06", "FPA", "t", "t", "FLAG", "boundary_stable", {})
    with pytest.raises(InputRefused) as refused:
        evaluate(ctx(CLEAN), [g02, g06])
    assert [p.where for p in refused.value.problems] == ["R-TEST-06"]
    same = Rule(
        "R-TEST-07", "FPA", "t", "t", "FLAG", "boundary_stable", {"load_bearing_share": 0.1}
    )
    assert evaluate(ctx(CLEAN), [g02, same]) == []
    assert evaluate(ctx(CLEAN), [g02]) == []  # G-02 alone keeps its own share
    for bad in ("abc", True, None, [1]):  # Fable B1 on #86: a refusal, never a crash
        odd = Rule(
            "R-TEST-03", "FPA", "t", "t", "BLOCK", "grade_supports", {"load_bearing_share": bad}
        )
        with pytest.raises(InputRefused):
            evaluate(ctx(CLEAN), [odd, g06])
    blocking = Rule("R-TEST-09", "FPA", "t", "t", "BLOCK", "demand_basis_graded", {})
    with pytest.raises(InputRefused):  # Fable m2 on #86: G-09 is a FLAG only
        evaluate(ctx(CLEAN), [blocking])
