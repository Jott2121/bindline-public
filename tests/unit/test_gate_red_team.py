"""Red-team pass 1 fixes F-3, F-4 and the closing line (`docs/gate/red-team-fixes.md`). IDs
RT-01..RT-09. Cards that are not synthetic are built here only, never committed (ADR-0034). All
data is synthetic; no T5 or T6 seed."""

import hashlib
import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_audit_overrides import rows, run
from test_gate_checks import AS_OF, CARDS, MAP, cell, ctx, rule, total
from test_gate_run import claim, lines, setup

from bindline.cards import validate
from bindline.cards.model import EMPTY_SHA1, EMPTY_SHA256, EMPTY_TREE, Card
from bindline.cli import main
from bindline.gate.checks import Context, evaluate
from bindline.gate.headline import dispositions, page, totals
from bindline.gate.run import clauses

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
LAB = (REPO / "examples" / "cards" / "C-0001.json").read_text(encoding="utf-8")


def digits(seed: bytes, n: int) -> str:
    return hashlib.sha256(seed).hexdigest()[:n]  # random-looking


def measured(card_id: str = "C-0901", **change: Any) -> dict[str, Any]:
    """C-0001 as a measured LAB card: not synthetic, with random-looking hashes."""
    doc: dict[str, Any] = json.loads(LAB) | {"card_id": card_id, "is_synthetic": False}
    doc["provenance"] = {"receipt_hash": "sha256:" + digits(b"trials", 64),
                         "sampling_protocol_hash": "sha256:" + digits(b"protocol", 64),
                         "harness_commit": digits(b"harness", 40)}  # fmt: skip
    return doc | change


MEASURED = {"C-0901": Card.model_validate_json(json.dumps(measured()))}
# line 2 total; 3 cites synthetic C-0001 only; 4 the measured card; 5 both; 6 PRIOR only, small
PLAN = [total("BU1", 80, "9.1"), cell("BU1", "intake", "a", 20, "3"),
        cell("BU1", "intake", "b", 20, "3", card_ids="C-0901"),
        cell("BU1", "intake", "c", 20, "3", card_ids="C-0001;C-0901"),
        cell("BU1", "triage", "d", 20, "0.1", card_ids="C-0003")]  # fmt: skip


def both(rows_: list[list[str]]) -> Context:
    plain = ctx(rows_)
    return Context(plain.plan, {**CARDS, **MEASURED}, {}, MAP, AS_OF)


def test_rt01_r3_probe_the_quickstarts_synthetic_lab_card_is_marked_everywhere(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = run(tmp_path, None)
    assert code == 20
    said = capsys.readouterr().out.strip()
    assert said == f"blocked: 8 findings; 1 claim (2 FTE) is supported only by synthetic " \
                   f"cards; outputs in {out}"  # fmt: skip
    receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["synthetic_cards"] == ["C-0001", "C-0002", "C-0003", "C-0004"]
    html = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert 'title="Supported only by synthetic cards: 2"' in html
    assert "Supported by live evidence:" not in html  # no bar segment says live
    assert ".synthetic{background:#a5d6a7}" in html


def test_rt02_synthetic_sits_between_supported_and_unevidenced_with_and_without_overrides() -> None:
    context = both(PLAN)
    assert dispositions(context, []) == {3: "synthetic", 4: "supported", 5: "supported",
                                         6: "unevidenced"}  # fmt: skip
    ((_, sums),) = totals(context, []).items()
    assert list(sums) == ["claimed", "blocked", "flagged", "supported", "synthetic", "unevidenced"]
    assert (sums["supported"], sums["synthetic"]) == (Decimal(6), Decimal(3))
    ((_, sums),) = totals(context, [], frozenset()).items()
    assert list(sums)[3:] == ["flagged", "supported", "synthetic", "unevidenced"]
    text = page(context, [], "2026-11-01T00:00:00Z", "abc").decode()
    assert '<i class="supported" style="width:' in text  # a supported bar segment
    key = text[text.index('class="key"') :]
    assert key.index("Supported by live") < key.index("Supported only by synthetic") < \
        key.index("Passes, no live")  # fmt: skip


def test_rt03_g12_fires_on_synthetic_only_support_and_a_synthetic_demand_basis() -> None:
    g12 = [rule("no_synthetic_support")]
    fte = {"claim_type": "fte-reduction", "card_ids": "C-0901"}
    plan = [*PLAN[:-1], cell("BU1", "intake", "e", 20, "0.1", **fte, demand_basis="C-0003")]
    found = evaluate(both(plan), g12)
    assert [(f.rows[0].line, f.cards, f.reason) for f in found] == [
        (3, ("C-0001",), "its live LAB or FIELD support is synthetic only"),
        (6, ("C-0003",), "its demand basis C-0003 is synthetic"),
    ]
    assert {f.to_clear for f in found} == {
        "replace the synthetic cards with measured ones (docs/kit/)"}  # fmt: skip
    passing = [total("BU1", 40, "6"), *PLAN[2:4]]  # measured support, no demand basis
    assert evaluate(both(passing), g12) == []
    assert evaluate(both([total("BU1", 20, "0.1"), PLAN[4]]), g12) == []  # no LAB or FIELD


def test_rt04_g12_loads_from_a_rules_file_and_may_be_overridden(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = tmp_path / "rules"
    run(tmp_path, None, "first")
    capsys.readouterr()
    block = '\n[[rule]]\nid = "R-SYN-01"\nowner = "FPA"\nstatement = "s"\ncitation = "c"\n' \
            'severity = "BLOCK"\ncheck = "no_synthetic_support"\nparams = {}\n' \
            'fixtures = ["fixtures/pass.csv", "fixtures/evidence-fail.csv"]\n'  # fmt: skip
    with (rules / "fpa.toml").open("a", encoding="utf-8") as f:
        f.write(block)
    lead = {"rule_id": "R-SYN-01", "bu": "FIN-OPS", "region": "EU",
            "work_stream": "reconciliation", "job_family": "lead", "quarter": "2027-Q1",
            "max_claimed_saving": 2, "approver": "iaudit-02", "approver_role": "IAUDIT",
            "reason": "Measured cards replace the synthetic ones before the quarter starts.",
            "approved_at": "2026-11-20T00:00:00Z",
            "expires_at": "2027-02-01T00:00:00Z"}  # fmt: skip
    code, out = run(tmp_path, [lead])
    assert code == 20
    said = capsys.readouterr().out
    assert ", 1 overridden; outputs in" in said  # the overridden claim is not in a clause
    assert "synthetic cards" not in said
    (moved,) = rows(out / "overridden_claims.csv")
    assert (moved["rule_id"], moved["job_family"]) == ("R-SYN-01", "lead")
    assert not [r for r in rows(out / "blocked_claims.csv")
                if r["rule_id"] == "R-SYN-01" and r["job_family"] == "lead"]  # fmt: skip


def fit(block: str, n: int) -> str:
    return (block * n)[:n]


PLACEHOLDERS: dict[str, Callable[[int], str]] = {
    "zeros": lambda n: "0" * n,
    "four digits": lambda n: fit("0123", n - 4) + "3210",
    "block of 8": lambda n: fit("01234567", n),
    "block of 7, cut to length": lambda n: fit("abcdef1", n),
    "block of 16": lambda n: fit("0123456789abcdef", n),
    "deadbeefcafebabe": lambda n: fit("deadbeefcafebabe", n),
    "empty SHA-256": lambda _n: EMPTY_SHA256,
    "empty SHA-1": lambda _n: EMPTY_SHA1,
    "git empty tree": lambda _n: EMPTY_TREE,
}
ONLY = {"empty SHA-256": 64, "empty SHA-1": 40, "git empty tree": 40}  # a constant's own length
ACCEPTED: dict[str, Callable[[int], str]] = {
    "random-looking": lambda n: digits(b"real", n),
    "five digits": lambda n: fit("4" + "0123" * n, n),
    "block of 17": lambda n: fit("0123456789abcdef0", n),
}
FIELDS = {"receipt_hash": 64, "sampling_protocol_hash": 64, "harness_commit": 40}


def with_hash(field: str, hexes: str, **change: Any) -> str:
    doc = measured(**change)
    doc["provenance"][field] = hexes if field == "harness_commit" else "sha256:" + hexes
    return json.dumps(doc)


@pytest.mark.parametrize(
    ("field", "form"),
    [(f, p) for f in FIELDS for p in PLACEHOLDERS if ONLY.get(p, FIELDS[f]) == FIELDS[f]],
)
def test_rt05_v17_refuses_each_placeholder_on_a_card_that_is_not_synthetic(
    field: str, form: str
) -> None:
    hexes = PLACEHOLDERS[form](FIELDS[field])
    result = validate.check_text(with_hash(field, hexes))
    assert (result.rule, field in result.message) == ("V-17", True)
    assert validate.check_text(with_hash(field, hexes, is_synthetic=True)).rule == "OK"


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("form", ACCEPTED)
def test_rt06_v17_accepts_a_hash_that_is_not_a_placeholder(field: str, form: str) -> None:
    assert validate.check_text(with_hash(field, ACCEPTED[form](FIELDS[field]))).rule == "OK"


G10 = '\n[[rule]]\nid = "R-SIG-01"\nowner = "IAUDIT"\nstatement = "s"\ncitation = "c"\n' \
      'severity = "BLOCK"\ncheck = "card_signed"\nparams = {}\n' \
      'fixtures = ["pass.csv", "fail.csv"]\n'  # fmt: skip


def test_rt07_r4_probe_a_zero_hash_card_is_refused_and_a_self_signed_one_fires_g10(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = setup(tmp_path, claim("intake", "C-0901"))
    with (tmp_path / "rules" / "fpa.toml").open("a", encoding="utf-8") as f:
        f.write(G10)
    signed = {"signer": "ops-lead-01", "role": "BU-OPS", "signed_at": "2026-10-21T00:00:00Z"}
    card = tmp_path / "cards" / "C-0901.json"
    zero = measured(signed_by=signed)
    zero["provenance"]["receipt_hash"] = "sha256:" + "0" * 64
    card.write_text(json.dumps(zero), encoding="utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "zero")]) == 30
    assert "V-17" in capsys.readouterr().out
    card.write_text(json.dumps(measured(signed_by=signed)), encoding="utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "self")]) == 20
    (line,) = lines(tmp_path / "self")
    assert (line["rule_id"], line["card_id"], line["reason"], line["to_clear"]) == (
        "R-SIG-01", "C-0901", "card signed by the claim's own owner role",
        "have it signed by a role that does not own the claim")  # fmt: skip
    card.write_text(json.dumps(measured(signed_by=signed | {"role": "IAUDIT"})), "utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "other")]) == 0


def test_rt08_g10_compares_the_signer_role_with_this_claims_owner_only() -> None:
    signed = {"signer": "fpa-01", "role": "FPA", "signed_at": "2026-10-21T00:00:00Z"}
    card = Card.model_validate_json(json.dumps(measured(signed_by=signed)))
    plan = [total("BU1", 40, "6"), cell("BU1", "intake", "a", 20, "3", card_ids="C-0901"),
            cell("BU1", "intake", "b", 20, "3", card_ids="C-0901", claim_owner="FPA")]  # fmt: skip
    context = Context(ctx(plan).plan, {**CARDS, "C-0901": card}, {}, MAP, AS_OF)
    found = evaluate(context, [rule("card_signed")])
    assert [(f.rows[0].line, f.reason) for f in found] == [
        (4, "card signed by the claim's own owner role")]  # fmt: skip


def test_rt09_the_closing_line_in_each_case(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    context = both(PLAN)
    assert clauses(context, [], frozenset()) == (
        "; 1 claim (0.1 FTE) passes with no live LAB or FIELD evidence"
        "; 1 claim (3 FTE) is supported only by synthetic cards")  # fmt: skip
    two = [total("BU1", 80, "6.2"), cell("BU1", "intake", "a", 20, "3"),
           cell("BU1", "intake", "b", 20, "3"),
           cell("BU1", "triage", "c", 20, "0.1", card_ids="C-0003"),
           cell("BU1", "triage", "d", 20, "0.1", card_ids="C-0003")]  # fmt: skip
    assert clauses(ctx(two), [], frozenset()) == (
        "; 2 claims (0.2 FTE) pass with no live LAB or FIELD evidence"
        "; 2 claims (6 FTE) are supported only by synthetic cards")  # fmt: skip
    cases = [
        (claim("intake", "C-0901"), 0, "no findings"),
        (claim("intake", "C-0001"), 0,
         "no findings; 1 claim (3 FTE) is supported only by synthetic cards"),
        (claim("intake", "C-0001", claim_type="fte-reduction", demand_basis="C-0003"), 10,
         "flagged: 1 findings"),
        (claim("triage", "C-0003"), 20, "blocked: 1 findings"),
    ]  # fmt: skip
    for index, (claim_row, code, said) in enumerate(cases):
        tmp = tmp_path / str(index)
        tmp.mkdir()
        args = setup(tmp, claim_row)
        (tmp / "cards" / "C-0901.json").write_text(json.dumps(measured()), "utf-8")
        assert main(["check", *args, "--out", str(tmp / "out")]) == code
        assert capsys.readouterr().out.strip() == f"{said}; outputs in {tmp / 'out'}"
        receipt = json.loads((tmp / "out" / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["synthetic_cards"] == ["C-0001", "C-0002", "C-0003"]  # cited or not
