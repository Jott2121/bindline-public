"""Boundary and comparison pins for the gate's rules (Fable's deep dive, area 1, finding 6),
IDs GB-01..GB-08. Each test is aimed at a mutation that survived the existing suite.

Synthetic cards only (examples/cards): C-0001 LAB `recon.faulted`, measured 2026-10-20, expiring
2027-01-18; C-0003 PRIOR `ticket.triage`. No T5 or T6 seed.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from test_gate_checks import AS_OF, CARDS, HEADER, cell, ctx, rule, total
from test_gate_run import claim, lines, setup

from bindline.cli import main
from bindline.gate.checks import evaluate

EXPIRY = datetime(2027, 1, 18, tzinfo=UTC)
MEASURED = datetime(2026, 10, 20, tzinfo=UTC)


def checks(found: list) -> list[str]:  # type: ignore[type-arg]
    return sorted(f.rule.check for f in found)


def test_gb01_g05_compares_headcount_and_baseline_not_only_the_claims() -> None:
    claims_ok = [cell("BU1", "intake", "analyst", 20, "3"), cell("BU1", "intake", "lead", 10)]
    assert checks(evaluate(ctx([total("BU1", 30, "3"), *claims_ok]), [rule("conserves")])) == []
    head_only = total("BU1", 31, "3")
    head_only[HEADER.index("baseline")] = "30"  # only the headcount disagrees
    heads = [head_only, *claims_ok]
    assert checks(evaluate(ctx(heads), [rule("conserves")])) == ["conserves"]
    base = [total("BU1", 30, "3"),
            cell("BU1", "intake", "analyst", 20, "3", baseline="21"),
            cell("BU1", "intake", "lead", 10)]  # fmt: skip
    assert checks(evaluate(ctx(base), [rule("conserves")])) == ["conserves"]


def test_gb02_g03_counts_claims_per_quarter() -> None:
    later = total("BU1", 20, "3")
    later[HEADER.index("quarter")] = "2027-Q2"
    rows = [total("BU1", 20, "3"), cell("BU1", "intake", "analyst", 20, "3"), later,
            cell("BU1", "intake", "analyst", 20, "3", quarter="2027-Q2")]  # fmt: skip
    assert "single_claim" not in checks(evaluate(ctx(rows), [rule("single_claim")]))


def test_gb03_g01_reads_only_cards_of_the_claims_task_class() -> None:
    late = datetime(2027, 2, 1, tzinfo=UTC)  # C-0001 has expired
    own = [total("BU1", 20, "3"), cell("BU1", "intake", "analyst", 20, "3")]
    assert checks(evaluate(ctx(own, late), [rule("not_expired")])) == ["not_expired"]
    other = [total("BU1", 20, "3"), cell("BU1", "triage", "analyst", 20, "3")]
    assert checks(evaluate(ctx(other, late), [rule("not_expired")])) == []


def test_gb04_a_card_is_expired_at_its_expiry_instant_and_live_just_before() -> None:
    rows = [total("BU1", 20, "3"), cell("BU1", "intake", "analyst", 20, "3")]
    assert checks(evaluate(ctx(rows, EXPIRY), [rule("not_expired")])) == ["not_expired"]
    before = datetime(2027, 1, 17, 23, 59, 59, tzinfo=UTC)
    assert checks(evaluate(ctx(rows, before), [rule("not_expired")])) == []
    # G-02: at the expiry instant the LAB card no longer supports a load-bearing claim
    assert checks(evaluate(ctx(rows, EXPIRY), [rule("grade_supports")])) == ["grade_supports"]
    assert checks(evaluate(ctx(rows, before), [rule("grade_supports")])) == []


def test_gb05_a_card_supports_from_its_measured_instant() -> None:
    rows = [total("BU1", 20, "3"), cell("BU1", "intake", "analyst", 20, "3")]
    assert checks(evaluate(ctx(rows, MEASURED), [rule("grade_supports")])) == []
    early = datetime(2026, 10, 19, 23, 59, 59, tzinfo=UTC)
    assert checks(evaluate(ctx(rows, early), [rule("grade_supports")])) == ["grade_supports"]


def test_gb06_the_cell_size_floor_is_inclusive() -> None:
    at = [total("BU1", 10, "3"), cell("BU1", "intake", "analyst", 10, "3")]
    assert checks(evaluate(ctx(at), [rule("cell_size_at_least")])) == []
    below = [total("BU1", 9, "3"), cell("BU1", "intake", "analyst", 9, "3")]
    assert checks(evaluate(ctx(below), [rule("cell_size_at_least")])) == ["cell_size_at_least"]


def test_gb07_the_examples_are_where_the_pins_assume() -> None:
    """Fable on #132: read the card, not only this module's constants."""
    lab = CARDS["C-0001"]
    assert (lab.measured_at, lab.expires_at) == (MEASURED, EXPIRY)
    assert MEASURED < AS_OF < EXPIRY


def test_gb08_the_csv_reports_the_effective_grade_and_the_event_shortened_expiry(
    tmp_path: Path,
) -> None:
    """Class 7 (T6): an unknown performer version reads PRIOR, and an event at the measured
    instant ends the card then, in the blocked-claims CSV, not the declared values."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    path = tmp_path / "cards" / "C-0001.json"
    data = json.loads(path.read_text("utf-8"))
    data["performer"] |= {"version_status": "unknown", "version": None}
    path.write_text(json.dumps(data), "utf-8")
    (tmp_path / "cards" / "events.csv").write_text(
        "event,instant\nprotocol_change,2026-10-20T00:00:00Z\n", "utf-8")  # fmt: skip
    main(["check", *args, "--out", str(tmp_path / "out")])
    cited = [r for r in lines(tmp_path / "out") if r["card_id"] == "C-0001"]
    assert cited
    assert {r["grade"] for r in cited} == {"PRIOR"}
    assert {r["expires_at"] for r in cited} == {"2026-10-20T00:00:00Z"}
