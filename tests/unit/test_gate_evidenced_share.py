"""Red-team pass 1 fix F-1: G-11 `evidenced_share` (`docs/gate/red-team-fixes.md`), and the R-1
probe under F-5's `templates/rules`. IDs ES-01..ES-07. All cards are the committed synthetic
examples; no T5 or T6 seed."""

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_gate_checks import cell as row
from test_gate_checks import ctx, total

from bindline.cli import main
from bindline.gate.checks import Finding, evaluate, evidenced_share
from bindline.gate.overrides import Override, apply
from bindline.gate.plan import OPTIONAL, REQUIRED
from bindline.gate.registry import InputRefused, Rule

REPO = Path(__file__).resolve().parents[2]
QS, TEMPLATES = REPO / "examples" / "quickstart", REPO / "templates" / "rules"


def g11(**params: float) -> Rule:
    return Rule("R-UNEV-01", "FPA", "test", "test", "BLOCK", "evidenced_share", params)


def g02(share: float, check: str = "grade_supports") -> Rule:
    rid = "R-EVID-01" if check == "grade_supports" else "R-MRG-01"
    return Rule(rid, "FPA", "test", "test", "BLOCK", check, {"load_bearing_share": share})


def unev(plan: list[list[str]], **params: float) -> list[Finding]:
    """G-11's findings, run beside the G-02 rule it needs at the same `load_bearing_share`."""
    found = evaluate(ctx(plan), [g02(params.get("load_bearing_share", 0.05)), g11(**params)])
    return [f for f in found if f.rule.check == "evidenced_share"]


def line(supported: str, small: list[str], card: str = "C-0003") -> list[list[str]]:
    """One BU line: an intake claim with a live (synthetic) LAB card, and small claims citing
    `card`, by default a PRIOR card, so with no live LAB or FIELD support."""
    ws = "triage" if card == "C-0003" else "intake"
    rows = [row("BU1", "intake", "a", 40, supported)]
    rows += [row("BU1", ws, f"j{i}", 20, s, card_ids=card) for i, s in enumerate(small)]
    saving = sum((Decimal(s) for s in [supported, *small]), Decimal(0))
    return [total("BU1", 40 + 20 * len(small), str(saving)), *rows]


def test_es01_r1_probe_split_claims_under_5_percent_are_blocked_by_templates_rules(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    claims = [row("FIN-OPS", "triage", "agent", 10, "1", region=f"R{i:02d}") for i in range(25)]
    plan = io.StringIO()
    csv.writer(plan, lineterminator="\n").writerows(
        [list(REQUIRED + OPTIONAL), total("FIN-OPS", 250, "25"), *claims])  # fmt: skip
    path = tmp_path / "plan.csv"
    path.write_text(plan.getvalue(), encoding="utf-8")  # each 1 of 25: 4%, citing recon C-0001

    def check(rules: Path, out: str) -> int:
        return main(["check", str(path), "--cards", str(QS / "cards"), "--rules", str(rules),
                     "--as-of", "2026-12-01T00:00:00Z", "--out", str(tmp_path / out)])  # fmt: skip

    assert check(QS / "rules", "demo") == 0  # the quickstart's demo rules carry no G-11
    assert "25 claims (25 FTE) pass with no live" in capsys.readouterr().out
    assert check(TEMPLATES, "out") == 20
    found = list(csv.DictReader(io.StringIO((tmp_path / "out" / "blocked_claims.csv").read_text())))
    assert {r["rule_id"] for r in found} == {"R-UNEV-01"}
    assert len(found) == 26  # the bu_total row and all 25 claims
    assert {(r["reason"], r["to_clear"]) for r in found} == {(
        "unevidenced claims are 25 of the BU line (100%), above the cap of 10%",
        "attach live LAB or FIELD cards to these claims, or cut them by at least 25")}  # fmt: skip


def test_es02_g11_does_not_fire_at_exactly_the_cap_and_fires_just_above() -> None:
    assert unev(line("27", ["1", "1", "1"])) == []  # 3 of 30: exactly 10%
    (found,) = unev(line("27", ["1", "1", "1.01"]))  # 3.01 of 30.01
    assert [r.line for r in found.rows] == [2, 4, 5, 6]  # the bu_total row and the three claims
    assert (found.cards, found.place) == ((), ("BU1", "2027-Q1"))
    assert (
        found.reason == "unevidenced claims are 3.01 of the BU line (10.1%), above the cap of 10%"
    )
    assert found.to_clear.endswith("cut them by at least 0.01")  # 3.00 of 30.00 is the cap


def test_es03_synthetic_support_counts_as_evidenced_here() -> None:
    assert unev(line("27", ["1", "1", "1.01"], card="C-0001")) == []


def test_es04_claims_g02_blocks_are_not_counted_and_the_floor_is_the_rule_s_own() -> None:
    plan = line("26", ["4"])  # 4 of 30 is load-bearing at 5%: G-02 blocks it
    assert unev(plan) == []
    assert [f.rule.check for f in evaluate(ctx(plan), [g02(0.05)])] == ["grade_supports"]
    (found,) = unev(plan, load_bearing_share=0.2)  # below 6 of 30: counted
    assert "are 4 of the BU line (13.4%)" in found.reason


def test_es05_g11_needs_g02_one_load_bearing_share_and_a_cap_in_range() -> None:
    plan = ctx(line("27", ["1"]))
    assert evaluate(plan, [g02(0.05), g11(load_bearing_share=0.05)]) == []
    one = "load_bearing_share must be one value across G-02, G-06 and G-11"
    for rules, why in [
        ([g11()], "evidenced_share needs a grade_supports (G-02) rule in the same rules folder"),
        ([g02(0.05), g11(load_bearing_share=0.1)], one),
        ([g02(0.1), g11()], one),  # G-11's default is G-02's, 0.05
        ([g02(0.05), g11(max_unevidenced_share=0)], "max_unevidenced_share is out of range"),
        ([g02(0.05), g11(max_unevidenced_share=1.5)], "max_unevidenced_share is out of range"),
    ]:  # fmt: skip
        with pytest.raises(InputRefused) as refused:
            evaluate(plan, rules)
        assert [(p.where, p.reason) for p in refused.value.problems] == [("R-UNEV-01", why)]
    with pytest.raises(InputRefused) as refused:  # G-11 equals G-02, but G-06 differs (#251 m-2)
        evaluate(plan, [g02(0.05), g02(0.1, "boundary_stable"), g11()])
    assert [(p.where, p.reason) for p in refused.value.problems] == [
        ("R-MRG-01", "load_bearing_share differs between G-02 and G-06"),
        ("R-UNEV-01", one),
    ]
    assert evaluate(plan, [g02(0.1), g02(0.1, "boundary_stable"), g11(load_bearing_share=0.1)]) \
        == []  # fmt: skip


def test_es05b_a_g11_rules_folder_without_g02_is_refused_with_exit_30(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = tmp_path / "rules"
    rules.mkdir()
    (rules / "task_classes.toml").write_bytes((TEMPLATES / "task_classes.toml").read_bytes())
    text = (TEMPLATES / "rules.toml").read_text(encoding="utf-8")
    (block,) = [b for b in text.split("[[rule]]") if 'check = "evidenced_share"' in b]
    (rules / "rules.toml").write_text("[[rule]]" + block, encoding="utf-8")
    for name in ("pass.csv", "unevidenced-fail.csv"):
        (rules / "fixtures").mkdir(exist_ok=True)
        (rules / "fixtures" / name).write_bytes((TEMPLATES / "fixtures" / name).read_bytes())
    args = [
        "check",
        str(rules / "fixtures" / "pass.csv"),
        "--cards",
        str(QS / "cards"),
        "--rules",
        str(rules),
        "--as-of",
        "2026-12-01T00:00:00Z",
        "--out",
        str(tmp_path / "o"),
    ]
    assert main(args) == 30
    assert "evidenced_share needs a grade_supports (G-02) rule" in capsys.readouterr().out


def test_es06_to_clear_is_the_smallest_cut_that_reaches_the_cap() -> None:
    # S = 6 of L = 30, C = 10%. Cutting A leaves (6 - A) / (30 - A) <= 0.1, so
    # A >= (6 - 0.1 * 30) / (1 - 0.1) = 3 / 0.9 = 3.333..., rounded up to 3.34.
    (found,) = unev(line("24", ["1"] * 6))
    assert found.to_clear == "attach live LAB or FIELD cards to these claims, or cut them by " \
                             "at least 3.34"  # fmt: skip
    # Cut 3.34 (two claims dropped, a third cut to 0.66): 2.66 of 26.66 is 9.98%, so it clears.
    assert unev(line("24", ["1", "1", "0.66"])) == []
    # Cut 3.33: 2.67 of 26.67 is 10.01%, so 3.33 is not enough.
    assert unev(line("24", ["1", "1", "0.67"])) != []


def test_es07_a_g11_block_is_overridable_only_when_it_cites_one_counted_claim() -> None:
    rule = g11(load_bearing_share=0.2)  # a floor above the cap, so one claim can exceed it
    as_of = datetime(2026, 11, 1, tzinfo=UTC)
    window = (datetime(2026, 10, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC))

    def override(found: object) -> list[Override]:
        cell = found.rows[1].key  # type: ignore[attr-defined]  # the first counted claim
        why = "Pilot cards are due before the quarter starts."
        return [Override(1, rule.id, cell, "2027-Q1", Decimal(5), "iaudit-02", "IAUDIT", why,
                         *window)]  # fmt: skip

    (one,) = unev(line("8.5", ["1.5"]), **rule.params)  # 1.5 of 10 is above 10%, below 2
    kept, applied, _ = apply([one], override(one), as_of)
    assert (kept, [a.finding for a in applied]) == ([], [one])
    (two,) = unev(line("8", ["1", "1"]), **rule.params)
    kept, applied, unused = apply([two], override(two), as_of)
    assert (kept, applied, unused[0][1]) == ([two], [], "matches no blocked claim")


def redirected(*, with_total: bool) -> list[list[str]]:
    """BU1 holds 27 supported; three BU2 claims of 1.2 cite PRIOR C-0003 and are saved in BU1's
    triage cells, so they count toward BU1's line of 30.6 (G-2)."""
    bu1 = [row("BU1", "intake", "a", 40, "27"), *(row("BU1", "triage", f"t{i}", 20)
                                                    for i in range(3))]  # fmt: skip
    bu2 = [row("BU2", "triage", f"j{i}", 20, "1.2", card_ids="C-0003",
               saved_in=f"BU1/EU/triage/t{i}") for i in range(3)]  # fmt: skip
    totals = [total("BU1", 100, "30.6")] if with_total else []
    return [*totals, total("BU2", 60, "0"), *bu1, *bu2]


def test_es08_g11_counts_claims_toward_their_saved_in_bu_and_is_placed_there() -> None:
    (found,) = unev(redirected(with_total=True))
    assert found.place == ("BU1", "2027-Q1")
    assert [(r.row_type, r.key[0]) for r in found.rows] == [
        ("bu_total", "BU1"), ("cell", "BU2"), ("cell", "BU2"), ("cell", "BU2")]  # fmt: skip
    assert "are 3.6 of the BU line (11.8%)" in found.reason
    assert found.to_clear.endswith("cut them by at least 0.6")  # (3.6 - 3.06) / 0.9
    (found,) = unev(redirected(with_total=False))  # G-05 reports the missing total (#251 m-4)
    assert (found.place, {r.key[0] for r in found.rows}) == (("BU1", "2027-Q1"), {"BU2"})


def test_es09_a_claim_exactly_at_the_floor_is_g02_s_and_not_counted() -> None:
    plan = line("25.5", ["1.5", "1.5", "1.5"])  # 1.5 of 30 is exactly the 5% floor
    found = evaluate(ctx(plan), [g02(0.05), g11()])
    assert [f.rule.check for f in found] == ["grade_supports"] * 3
    assert evidenced_share(ctx(plan), {}) == []  # G-11 alone counts none of them
