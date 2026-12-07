"""Gate test gaps, part 2, IDs GG-01..GG-07 (Fable's deep dive, area 1, finding 6).

Each test kills a single-line mutation that the suite let through: G-09 reading the declared
grade, the adapter's choice (version-unknown, full tie, live edges), the receipt's run id and
source hashes, the headline's precedence and BU, EST-N's tolerance and the importer's `t="str"`.
Cards are the committed synthetic examples or built from C-0001. No T5 or T6 seed.
"""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_gate_adapter import card
from test_gate_checks import CARDS, MAP, cell, ctx, rule, total
from test_gate_registry import GOOD, wheres
from test_gate_run import claim, setup
from test_gate_xlsx import book, reasons

from bindline.cli import main
from bindline.gate.adapter import chosen
from bindline.gate.checks import Context, evaluate
from bindline.gate.headline import dispositions, totals
from bindline.gate.registry import InputRefused, load_cards

UNKNOWN = {"version_status": "unknown", "version": None}


def unknown_field(card_id: str) -> object:
    """A FIELD card whose performer version is unknown: its effective grade is PRIOR (ADR-0009)."""
    return card(card_id, grade="FIELD",
                performer=card().performer.model_dump(mode="json") | UNKNOWN)  # fmt: skip


def test_gg01_g09_reads_the_demand_basis_effective_grade() -> None:
    rows = [total("BU1", 30, "3"),
            cell("BU1", "intake", "analyst", 20, "3", claim_type="fte-reduction",
                 demand_basis="C-0020"), cell("BU1", "intake", "lead", 10)]  # fmt: skip
    base = ctx(rows)
    cards = {**CARDS, "C-0020": unknown_field("C-0020")}
    context = Context(base.plan, cards, {}, MAP, base.as_of)  # type: ignore[arg-type]
    (flag,) = evaluate(context, [rule("demand_basis_graded", "FLAG")])
    assert flag.cards == ("C-0001", "C-0020")


def test_gg02_the_adapter_skips_a_version_unknown_card_and_breaks_a_full_tie_by_id() -> None:
    as_of = datetime(2026, 11, 1, tzinfo=UTC)
    assert chosen({"C-0020": unknown_field("C-0020")}, {}, as_of) == {}  # type: ignore[dict-item]
    twins = {i: card(i) for i in ("C-0011", "C-0010")}  # same grade, same measured_at
    assert chosen(twins, {}, as_of)["recon.faulted"].card_id == "C-0010"


def test_gg03_a_card_is_live_from_its_measured_instant_up_to_not_at_its_expiry() -> None:
    lab = card("C-0010")
    assert chosen({"C-0010": lab}, {}, lab.measured_at) == {"recon.faulted": lab}
    assert chosen({"C-0010": lab}, {}, lab.expires_at) == {}


def test_gg04_the_run_id_includes_as_of_and_the_card_model_is_hashed(tmp_path: Path) -> None:
    args = setup(tmp_path, claim("intake", "C-0001"))
    receipts = []
    for name, instant in (("a", "2026-11-01T00:00:00Z"), ("b", "2026-11-02T00:00:00Z")):
        argv = ["check", *args[:-1], instant, "--out", str(tmp_path / name)]
        assert main(argv) == 0
        receipts.append(json.loads((tmp_path / name / "receipt.json").read_text()))
    assert receipts[0]["inputs"] == receipts[1]["inputs"]
    assert receipts[0]["run_id"] != receipts[1]["run_id"]
    assert "cards/model.py" in receipts[0]["gate_source"]


def test_gg05_block_wins_over_flag_and_the_headline_bu_is_where_the_saving_lands() -> None:
    """Line 3 is blocked by G-03 and flagged by G-09; line 6 is PLAT's claim saved in BU1."""
    rows = [total("BU1", 30, "3"),
            cell("BU1", "intake", "analyst", 20, "2", claim_type="fte-reduction",
                 demand_basis="C-0003"),
            cell("BU1", "intake", "lead", 10), total("PLAT", 10, "0"),
            cell("PLAT", "intake", "eng", 10, "1", claim_owner="PLATFORM",
                 saved_in="BU1/EU/intake/analyst")]  # fmt: skip
    context = ctx(rows)
    found = evaluate(context, [rule("single_claim"), rule("demand_basis_graded", "FLAG")])
    assert {f.severity for f in found if 3 in [r.line for r in f.rows]} == {"BLOCK", "FLAG"}
    assert dispositions(context, found) == {3: "blocked", 6: "blocked"}
    groups = set(totals(context, []))
    assert groups == {("2027-Q1", "BU1", "BU-OPS"), ("2027-Q1", "BU1", "PLATFORM")}
    assert sum(t["claimed"] for t in totals(context, []).values()) == Decimal("3")


def test_gg06_est_n_refuses_an_interval_off_by_more_than_0_006(tmp_path: Path) -> None:
    data = json.loads((GOOD / "hosted-known.json").read_text())
    data["metrics"]["success_at_80"]["ci_high"] = 0.81  # Wilson's 0.7987: 0.0113 off, not 10x
    (tmp_path / "off.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_cards(tmp_path)
    assert wheres(refused) == {("off.json", "EST-N")}


def test_gg07_a_formula_string_cell_is_refused_by_the_importer() -> None:
    cell_xml = '<row r="1"><c r="A1" t="str"><v>x</v></c></row>'
    assert reasons(book(cell_xml, ["<t>x</t>"])) == [
        "A1 a formula, boolean or error cell: paste values first"]  # fmt: skip
