"""Tests for src/bindline/gate/adapter.py, IDs GA-01..GA-07 (gate step 6; `docs/gate/design.md`
G-8 items 23-29; ADR-0020).

Synthetic cards built from the committed example C-0001; the queueing arithmetic in the checks
below is written out by hand, not taken from the frontier. No T5 or T6 seed.
"""

import csv
import io
import json
import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_gate_run import HEADER, RULES, claim, lines, row, setup

from bindline.cards.model import Card, Event
from bindline.cli import main
from bindline.frontier import model
from bindline.gate.adapter import Z90, Adapter, chosen, service
from bindline.gate.frontier import Pool, UnplaceableError
from bindline.gate.registry import InputRefused, load_frontier_settings, load_rules, wilson

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "cards" / "C-0001.json"
AS_OF = datetime(2026, 11, 1, tzinfo=UTC)
HOURS = Decimal("487.5")


def card(card_id: str = "C-0001", rework: float | None = 0.1, **changes: object) -> Card:
    data = json.loads(EXAMPLE.read_text(encoding="utf-8")) | {"card_id": card_id}
    if rework is not None:
        low, high = wilson(rework, 100)
        interval = {"ci_low": round(low, 4), "ci_high": round(high, 4)}
        data["metrics"]["rework_rate"] = {"estimate": rework, "n": 100, "ci_method": "wilson"}
        data["metrics"]["rework_rate"] |= interval
    if changes.get("grade") == "FIELD":
        data["provenance"]["org_scope"] = "synthetic example org"
    return Card.model_validate_json(json.dumps(data | changes))


def pool(
    fte: str = "4", volume: str = "1000", classes: tuple[str, ...] = ("recon.faulted",)
) -> Pool:
    return Pool("P1", "2027-Q1", Decimal(fte), Decimal(volume), classes)


def test_ga01_review_time_and_spread_are_the_cards_lognormal() -> None:
    svc = service(card())
    assert svc is not None
    sigma = math.log(9.5 / 4.0) / 1.2815515655446004
    assert (svc.mean, svc.cv, svc.accept) == pytest.approx(
        (4.0 * math.exp(sigma**2 / 2), math.sqrt(math.exp(sigma**2) - 1), 0.9))  # fmt: skip
    same = {"verify_minutes_median": 3.0, "verify_minutes_p90": 3.0}
    flat = service(card(metrics=card().metrics.model_dump(mode="json") | same))
    assert flat is not None
    assert (flat.mean, flat.cv) == (3.0, 0.0)
    assert service(card(rework=None)) is None  # no rework rate: cannot be placed
    assert service(card(rework=1.0)) is None  # nothing is ever accepted


def test_ga02_the_live_lab_or_field_card_of_the_highest_grade_newest_on_a_tie() -> None:
    lab_old, lab_new = card("C-0010"), card("C-0011", measured_at="2026-10-25T00:00:00Z")
    field = card("C-0012", grade="FIELD")
    expired = card("C-0013", grade="FIELD", expires_at="2026-10-31T00:00:00Z")
    unknown = card("C-0014", grade="FIELD", performer=card().performer.model_dump(mode="json") |
                   {"version_status": "unknown", "version": None})  # fmt: skip
    cards = {c.card_id: c for c in (lab_old, lab_new, expired, unknown)}
    assert chosen(cards, {}, AS_OF)["recon.faulted"].card_id == "C-0011"
    assert chosen(cards | {"C-0012": field}, {}, AS_OF)["recon.faulted"].card_id == "C-0012"
    fired: dict[Event, tuple[datetime, ...]] = {
        "protocol_change": (datetime(2026, 10, 30, tzinfo=UTC),)
    }
    assert chosen({"C-0011": lab_new}, fired, AS_OF) == {}  # an event ended it
    assert chosen({"C-0011": lab_new}, {}, AS_OF - timedelta(days=30)) == {}  # not yet measured


def test_ga03_the_pool_maps_fte_and_volume_onto_the_frontier() -> None:
    svc = service(card())
    assert svc is not None
    adapter = Adapter({"recon.faulted": card()}, HOURS)
    mapped = adapter.pool(pool("4.5", "1000"))
    assert (mapped.c, mapped.s, mapped.lam_h, mapped.p_a) == pytest.approx(
        (4, svc.mean * 4 / 4.5, 0.0, 0.9))  # fmt: skip
    assert mapped.lam_a == pytest.approx(1000 / (487.5 * 60))
    half = adapter.pool(pool("0.5"))
    assert (half.c, half.s) == pytest.approx((1, svc.mean * 2))  # one reviewer at half speed


def test_ga04_region_is_demand_hours_over_fte_hours_and_odd_pools_are_refused() -> None:
    svc = service(card())
    assert svc is not None
    adapter = Adapter({"recon.faulted": card()}, HOURS)
    for volume in ("1000", "20000", "30000"):
        by_hand = float(volume) * svc.mean / 0.9 / (4 * 487.5 * 60)
        region = adapter.region(pool("4", volume))
        assert (region.falling, float(region.distance)) == pytest.approx(
            (by_hand >= 1, abs(1 - by_hand))
        )
    assert isinstance(adapter.region(pool()).distance, Decimal)
    with pytest.raises(UnplaceableError, match="cannot be combined"):
        adapter.region(pool(classes=("recon.faulted", "ticket.triage")))
    with pytest.raises(UnplaceableError, match="no live LAB or FIELD card of task class ticket"):
        adapter.region(pool(classes=("ticket.triage",)))
    with pytest.raises(UnplaceableError, match="C-0001 lacks"):
        Adapter({"recon.faulted": card(rework=None)}, HOURS).validated(pool())


def test_ga05_validated_needs_the_limits_table_a_t3_class_and_acceptance_0_9() -> None:
    exact = 4.0 * math.exp(math.sqrt(math.log(2)) * Z90)  # a P90 that makes the CV exactly 1
    one = card(metrics=card().metrics.model_dump(mode="json") | {"verify_minutes_p90": exact})
    assert Adapter({"recon.faulted": one}, HOURS).validated(pool()) is False  # no table yet
    limits = {"exponential": 0.85}
    assert Adapter({"recon.faulted": one}, HOURS, limits).validated(pool()) is True
    assert Adapter({"recon.faulted": card()}, HOURS, limits).validated(pool()) is False  # CV 1.15


def test_ga06_frontier_toml_is_settings_not_rules(tmp_path: Path) -> None:
    assert load_frontier_settings(tmp_path / "frontier.toml") == (HOURS, None)
    (tmp_path / "frontier.toml").write_text(
        'hours_per_fte_quarter = 450\n[limits]\nlognormal = 0.8\n', encoding="utf-8")  # fmt: skip
    assert load_frontier_settings(tmp_path / "frontier.toml") == (Decimal(450), {"lognormal": 0.8})
    (tmp_path / "fpa.toml").write_text(RULES, encoding="utf-8")
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    assert [r.id for r in load_rules(tmp_path)] == ["R-DEM-01", "R-EVID-01"]
    for bad in ("hours_per_fte_quarter = 0\n", "band = 0.1\n", "[limits]\nexponential = 1.2\n"):
        (tmp_path / "frontier.toml").write_text(bad, encoding="utf-8")
        with pytest.raises(InputRefused):
            load_frontier_settings(tmp_path / "frontier.toml")


G04 = """
[[rule]]
id = "R-CAP-01"
owner = "FPA"
statement = "A claim's reviewer pool must not be in the falling region."
citation = "AI-claims policy section 4"
severity = "BLOCK"
check = "queue_region"
params = {}
fixtures = ["pass.csv", "fail.csv"]
"""


def test_ga07_bindline_check_runs_g04_on_the_frozen_frontier(tmp_path: Path) -> None:
    """Exit 30 while the card lacks a rework rate; then a clean pool and a falling one."""
    outcomes = []
    for name, volume, rework in (("a", "1000", None), ("b", "1000", 0.1), ("c", "30000", 0.1)):
        tmp = tmp_path / name
        tmp.mkdir()
        row = claim("intake", "C-0001", reviewer_pool="P1", planned_reviewer_fte="4",
                    agent_volume=volume)  # fmt: skip
        args = setup(tmp, row)
        (tmp / "rules" / "g04.toml").write_text(G04, encoding="utf-8")
        if rework is not None:
            (tmp / "cards" / "C-0001.json").write_text(card(rework=rework).model_dump_json())
        outcomes.append(main(["check", *args, "--out", str(tmp / "out")]))
    assert outcomes == [30, 0, 20]
    (line,) = lines(tmp_path / "c" / "out")
    assert (line["rule_id"], line["work_stream"]) == ("R-CAP-01", "intake")
    assert "pool P1 2027-Q1: FTE 4, volume 30000 is in the falling region" in line["reason"]


POOLS = """
[[rule]]
id = "R-CAP-02"
owner = "FPA"
statement = "Merging job families must not hide a falling pool."
citation = "AI-claims policy section 4"
severity = "FLAG"
check = "boundary_stable"
params = {}
fixtures = ["pass.csv", "fail.csv"]

[[rule]]
id = "R-CAP-08"
owner = "FPA"
statement = "A claim's pool should be inside the region T3 validated."
citation = "AI-claims policy section 4"
severity = "FLAG"
check = "inside_validated_region"
params = {}
fixtures = ["pass.csv", "fail.csv"]
"""


def test_ga08_bindline_check_writes_g04_g06_g08_and_the_unchecked_pool_line(tmp_path: Path) -> None:
    """Gate step 6b: P1 (1 FTE, 8,000 items) is falling and P2 (4 FTE, 1,000) is far, so their
    merge (5 FTE, 9,000, utilization about 0.34) flips G-04; P3 is falling on a cell no claim
    names; and with no [limits] table G-08 flags both claim pools (ADR-0022)."""
    pooled = {
        "a": ("P1", "1", "8000", "3"),
        "b": ("P2", "4", "1000", "3"),
        "c": ("P3", "1", "30000", "0"),
    }
    unclaimed = {"claim_owner": "", "claim_type": ""}
    rows = [claim("intake", "C-0001" if saving != "0" else "", job_family=family,
                  reviewer_pool=code, planned_reviewer_fte=fte, agent_volume=volume,
                  claimed_saving=saving, **({} if saving != "0" else unclaimed))
            for family, (code, fte, volume, saving) in pooled.items()]  # fmt: skip
    args = setup(tmp_path, rows[0])
    total = row(row_type="bu_total", bu="BU1", region="*", work_stream="*", job_family="*",
                headcount="60", baseline="60", claimed_saving="6")  # fmt: skip
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([HEADER, total, *rows])
    (tmp_path / "plan.csv").write_text(out.getvalue(), encoding="utf-8")
    (tmp_path / "rules" / "g04.toml").write_text(G04 + POOLS, encoding="utf-8")
    (tmp_path / "cards" / "C-0001.json").write_text(card().model_dump_json())
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 20
    found = sorted((x["rule_id"], x["severity"], x["job_family"]) for x in lines(tmp_path / "out"))
    assert found == [("R-CAP-01", "BLOCK", "a"), ("R-CAP-01", "FLAG", "*"),
                     ("R-CAP-02", "FLAG", "a"), ("R-CAP-02", "FLAG", "b"),
                     ("R-CAP-08", "FLAG", "a"), ("R-CAP-08", "FLAG", "b")]  # fmt: skip
    unchecked = next(x for x in lines(tmp_path / "out") if x["job_family"] == "*")
    assert "unchecked pool P3" in unchecked["reason"]


def test_ga09_a_frontier_input_refusal_is_unplaceable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fable m-1 on #111: model.InputError becomes UnplaceableError, so the gate exits 30."""

    def refuse(**_kwargs: object) -> None:
        raise model.InputError("out of range")

    monkeypatch.setattr(model, "Pool", refuse)
    with pytest.raises(UnplaceableError, match="refuses the pool's inputs"):
        Adapter({"recon.faulted": card()}, HOURS).region(pool())


def test_ga10_a_g08_rule_with_block_severity_is_refused(tmp_path: Path) -> None:
    """Fable B1 on #117: under K4 every pool is outside the empty region, so a BLOCK G-08 would
    block every claim pool; G-08 is a FLAG only (G-3; G-8 item 30)."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    block = POOLS.replace('severity = "FLAG"\ncheck = "inside_validated_region"',
                          'severity = "BLOCK"\ncheck = "inside_validated_region"')  # fmt: skip
    assert 'severity = "BLOCK"' in block
    (tmp_path / "rules" / "g08.toml").write_text(block, encoding="utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert not (tmp_path / "out").exists()


def test_ga11_an_extreme_card_cannot_place_a_pool_and_infinity_is_not_a_number() -> None:
    """Fable deep dive: a ratio that overflows is unplaceable, never a traceback; the card
    schema refuses Infinity and NaN."""
    extreme = {"verify_minutes_median": 1e-300, "verify_minutes_p90": 1.0}
    assert service(card(metrics=card().metrics.model_dump(mode="json") | extreme)) is None
    for bad in (math.inf, math.nan):
        with pytest.raises(ValueError, match="finite"):
            card(metrics=card().metrics.model_dump(mode="json") | {"verify_minutes_p90": bad})
