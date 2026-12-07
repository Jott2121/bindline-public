"""Tests for gate step 5b, IDs GF-01..GF-07 (`docs/gate/design.md`, G-3; G-8 items 14-22).

G-04, G-08 and G-06's G-04 half against the frontier stub, which answers from a table each test
sets: no frontier output, no queueing arithmetic. Synthetic cards; no T5 or T6 seed.
"""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_gate_checks import CARDS, MAP, cell, ctx, rule, total

from bindline.gate.checks import Context, Finding, cross_check, evaluate
from bindline.gate.frontier import Region, Stub, pools
from bindline.gate.headline import page
from bindline.gate.plan import PlanRefused
from bindline.gate.registry import InputRefused, load_reviewed, load_task_map
from bindline.gate.run import csv_bytes

FAR = Region(falling=False, distance=Decimal("0.3"))
NEAR = Region(falling=False, distance=Decimal("0.03"))
FALLING = Region(falling=True, distance=Decimal("0.1"))


def pool(code: str, fte: str = "4", volume: str = "100") -> dict[str, str]:
    return {"reviewer_pool": code, "planned_reviewer_fte": fte, "agent_volume": volume}


def plan(
    claim: dict[str, str] | None = None, lead: dict[str, str] | None = None
) -> list[list[str]]:
    first = cell("BU1", "intake", "analyst", 20, "3", **(claim or pool("P1")))
    return [total("BU1", 30, "3"), first, cell("BU1", "intake", "lead", 10, **(lead or {}))]


def run(rows: list[list[str]], regions: dict[str, Region], checks: list[str],
        valid: frozenset[str] = frozenset()) -> tuple[Context, list[Finding]]:  # fmt: skip
    context = replace(ctx(rows), frontier=Stub(regions, valid))
    flags = {"inside_validated_region"}  # a FLAG only (G-8 item 30)
    return context, evaluate(context, [rule(c, "FLAG" if c in flags else "BLOCK") for c in checks])


def test_gf01_g04_blocks_a_falling_pool_and_flags_the_band() -> None:
    _, found = run(plan(), {"P1": FALLING}, ["queue_region"])
    ((hit,),) = [found]
    assert (hit.severity, [r.line for r in hit.rows]) == ("BLOCK", [3])
    assert "pool P1 2027-Q1: FTE 4, volume 100 is in the falling region" in hit.reason
    _, near = run(plan(), {"P1": NEAR}, ["queue_region"])
    assert [f.severity for f in near] == ["FLAG"]
    assert run(plan(), {"P1": FAR}, ["queue_region"])[1] == []
    assert run(plan(pool("P1", volume="0")), {"P1": FALLING}, ["queue_region"])[1] == []


def test_gf02_an_unchecked_falling_pool_is_a_row_less_flag() -> None:
    context, found = run(plan(lead=pool("P2")), {"P1": FAR, "P2": FALLING}, ["queue_region"])
    ((hit,),) = [found]
    assert (hit.severity, hit.rows, hit.place) == ("FLAG", (), ("*", "2027-Q1"))
    assert hit.to_clear.startswith("name pool P2 on a claim's saved_in cell row")
    assert (
        "unchecked pool P2, 2027-Q1" in page(context, found, "2026-11-01T00:00:00Z", "r").decode()
    )
    assert "FLAG,R-TEST-12,FPA,test,*,*,*,*,2027-Q1," in csv_bytes(found, context, "r").decode()
    assert run(plan(lead=pool("P2")), {"P1": FAR, "P2": NEAR}, ["queue_region"])[1] == []


def test_gf03_g08_flags_claim_pools_outside_the_validated_region_only() -> None:
    regions = {"P1": FAR, "P2": FALLING}
    _, found = run(plan(lead=pool("P2")), regions, ["inside_validated_region"])
    assert [([r.line for r in f.rows], "T3 validated" in f.reason) for f in found] == [([3], True)]
    valid = frozenset({"P1"})
    assert run(plan(lead=pool("P2")), regions, ["inside_validated_region"], valid)[1] == []


def test_gf04_refusals_no_frontier_unplaceable_zero_fte_unpooled_reviewed_claim() -> None:
    with pytest.raises(InputRefused, match="needs the frozen frontier"):
        evaluate(ctx(plan()), [rule("queue_region")])
    with pytest.raises(InputRefused, match="reviewer_pool P1") as refused:
        run(plan(lead=pool("P2")), {}, ["queue_region"])
    assert "reviewer_pool P2" in str(refused.value)  # every unplaceable pool, in one refusal
    with pytest.raises(PlanRefused, match="a pool has reviewers"):
        ctx(plan(pool("P1", fte="0")))
    bare = ctx(plan({"reviewer_pool": ""}))
    with pytest.raises(InputRefused, match="carries no pool"):
        cross_check(bare.plan, CARDS, MAP, frozenset({"intake"}))
    cross_check(ctx(plan()).plan, CARDS, MAP, frozenset({"intake"}))


def merge(first: dict[str, str], second: dict[str, str]) -> list[list[str]]:
    return [total("BU1", 30, "3"), cell("BU1", "intake", "a", 15, "2", **first),
            cell("BU1", "intake", "b", 15, "1", **second)]  # fmt: skip


def test_gf05_g06_flags_a_merge_that_flips_g04_and_only_then() -> None:
    regions = {"P1": FAR, "P2": FAR, "P1+P2": FALLING}
    _, found = run(merge(pool("P1"), pool("P2")), regions, ["boundary_stable"])
    assert [(f.reason, [r.line for r in f.rows]) for f in found] == [
        ("merging the job families of BU1/EU/intake 2027-Q1 flips G-04", [3, 4])
    ]
    assert run(merge(pool("P1"), pool("P1")), regions, ["boundary_stable"])[1] == []
    assert run(merge(pool("P1"), {"card_ids": "C-0001"}), regions, ["boundary_stable"])[1] == []
    with pytest.raises(InputRefused, match=r"merged pool P1\+P2 \(G-06, G-8 item 19\)"):
        run(merge(pool("P1"), pool("P2")), {"P1": FAR, "P2": FAR}, ["boundary_stable"])
    held = {"P1": FALLING, "P2": FAR, "P1+P2": FALLING}
    assert run(merge(pool("P1"), pool("P2")), held, ["boundary_stable"])[1] == []


def test_gf06_a_pool_sums_each_row_once_across_the_plan() -> None:
    rows = [*plan(lead=pool("P1", fte="2", volume="50")), total("BU2", 10, "0"),
            cell("BU2", "intake", "x", 10, **pool("P1", fte="1", volume="5"))]  # fmt: skip
    (only,) = pools(ctx(rows).plan, MAP).values()
    assert (only.code, only.fte, only.volume, only.task_classes) == (
        "P1", Decimal(7), Decimal(155), ("recon.faulted",)
    )  # fmt: skip


TABLE = '[work_streams]\nintake = "recon.faulted"\n'


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ('reviewed_by_people = ["payroll"]\n' + TABLE, "not one of its work streams"),
        ('reviewed_by_people = ["intake", "intake"]\n' + TABLE, "repeated"),
        (TABLE + 'reviewed_by_people = ["intake"]\n', "not a task class"),  # under the table
        ('reviewed_by_people = "intake"\n' + TABLE, "must be a list"),
        (TABLE, None),
    ],
)
def test_gf07_the_map_reads_reviewed_by_people_above_its_table(
    tmp_path: Path, text: str, error: str | None
) -> None:
    path = tmp_path / "task_classes.toml"
    path.write_text(text, encoding="utf-8")
    if error:
        with pytest.raises(InputRefused, match=error):
            load_reviewed(path)
    else:
        assert load_task_map(path) == {"intake": "recon.faulted"}
        assert load_reviewed(path) == frozenset()
