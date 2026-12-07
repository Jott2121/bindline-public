"""Overrides with a named approver (`docs/gate/kit-and-audit.md`, B2). IDs OV-01..OV-09, with
OV-05b to OV-05g. All data is synthetic; no T5 or T6 seed."""

import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from bindline.cli import main

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
AS_OF = "2026-12-01T00:00:00Z"
TRIAGE = {"rule_id": "R-EVID-01", "bu": "FIN-OPS", "region": "EU", "work_stream": "triage",
          "job_family": "agent", "quarter": "2027-Q1", "max_claimed_saving": 4,
          "approver": "iaudit-02", "approver_role": "IAUDIT",
          "reason": "Pilot evidence is due in January; the CFO accepts the risk for Q1.",
          "approved_at": "2026-11-20T00:00:00Z", "expires_at": "2027-02-01T00:00:00Z"}  # fmt: skip


def toml(entries: list[dict[str, object]]) -> str:
    def value(v: object) -> str:
        return json.dumps(v) if isinstance(v, str) else str(v).lower() if isinstance(v, bool) \
            else str(v)  # fmt: skip

    return "".join("[[override]]\n" + "".join(f"{k} = {value(v)}\n" for k, v in e.items())
                   for e in entries)  # fmt: skip


def run(tmp_path: Path, entries: list[dict[str, object]] | None, out: str = "out",
        plan: Path = QS / "plan.csv") -> tuple[int, Path]:  # fmt: skip
    rules = tmp_path / "rules"
    if not rules.exists():
        shutil.copytree(QS / "rules", rules)
    if entries is not None:
        (rules / "overrides.toml").write_text(toml(entries), encoding="utf-8")
    args = ["check", str(plan), "--cards", str(QS / "cards"), "--rules", str(rules), "--as-of",
            AS_OF, "--out", str(tmp_path / out)]  # fmt: skip
    return main(args), tmp_path / out


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_ov01_without_the_file_nothing_changes(tmp_path: Path) -> None:
    code, out = run(tmp_path, None)
    assert code == 20
    assert not (out / "overridden_claims.csv").exists()
    page = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert "verridden" not in page
    assert set(json.loads((out / "receipt.json").read_text())["outputs"]) == {
        "blocked_claims.csv", "blocked_claims.html"}  # fmt: skip


def test_ov02_a_live_override_moves_the_block_and_names_its_approver(tmp_path: Path) -> None:
    code, out = run(tmp_path, [TRIAGE])
    assert code == 20  # the plan's other blocks remain
    blocks = [r for r in rows(out / "blocked_claims.csv") if r["severity"] == "BLOCK"]
    assert not [r for r in blocks if r["work_stream"] == "triage"]
    (moved,) = rows(out / "overridden_claims.csv")
    assert (moved["rule_id"], moved["work_stream"], moved["approver"], moved["approver_role"]) == (
        "R-EVID-01",
        "triage",
        "iaudit-02",
        "IAUDIT",
    )
    page = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert "<b>Overridden by</b> iaudit-02 (IAUDIT)" in page
    assert "Block overridden by a named approver" in page
    outputs = json.loads((out / "receipt.json").read_text())["outputs"]
    assert "overridden_claims.csv" in outputs


def test_ov03_a_run_whose_only_block_is_overridden_exits_10(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    fpa = (rules / "fpa.toml").read_text(encoding="utf-8")
    keep = [b for b in fpa.split("[[rule]]")[1:] if '"R-EVID-01"' in b]
    (rules / "fpa.toml").write_text("[[rule]]" + keep[0], encoding="utf-8")
    entry = {**TRIAGE, "max_claimed_saving": 3}
    code, _ = run(tmp_path, [entry], plan=rules / "fixtures" / "evidence-fail.csv")
    assert code == 10
    assert "0 findings, 1 overridden" in capsys.readouterr().out


NOT_APPLIED = {
    "expired": (
        {**TRIAGE, "approved_at": "2026-08-01T00:00:00Z", "expires_at": "2026-10-01T00:00:00Z"},
        "not live at as_of",
    ),
    "claim grew": ({**TRIAGE, "max_claimed_saving": 3}, "above its maximum"),
    "a float not exact in binary": (  # read by its short text, 0.1 (#232 m-3)
        {**TRIAGE, "max_claimed_saving": 0.1},
        "above its maximum",
    ),
    "20 places": (  # the most places a cap may have (#230 m-2)
        {**TRIAGE, "max_claimed_saving": "0.00000000000000000001"},
        "above its maximum",
    ),
    "owner approves": (
        {**TRIAGE, "approver_role": "BU-OPS"},
        "the approver role is the claim owner",
    ),
    "no such claim": ({**TRIAGE, "job_family": "lead"}, "matches no blocked claim"),
    "expires at as_of": ({**TRIAGE, "expires_at": AS_OF}, "not live at as_of"),
    "names saved_in": ({**TRIAGE, "bu": "OTHER"}, "matches no blocked claim"),
}


@pytest.mark.parametrize(("entry", "why"), NOT_APPLIED.values(), ids=list(NOT_APPLIED))
def test_ov04_an_override_that_does_not_apply_is_listed_never_silent(
    tmp_path: Path, entry: dict[str, object], why: str
) -> None:
    code, out = run(tmp_path, [entry])
    assert code == 20
    assert rows(out / "overridden_claims.csv") == []
    assert [r for r in rows(out / "blocked_claims.csv") if r["work_stream"] == "triage"]
    page = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert "not applied" in page
    assert why in page


REFUSED = {
    "unknown rule": {**TRIAGE, "rule_id": "R-NONE-01"},
    "a FLAG": {**TRIAGE, "rule_id": "R-DEM-01"},
    "double counting": {**TRIAGE, "rule_id": "R-DBL-01"},
    "totals": {**TRIAGE, "rule_id": "R-SUM-01"},
    "a name": {**TRIAGE, "approver": "Jane Doe"},
    "short reason": {**TRIAGE, "reason": "CFO said so"},
    "too long": {**TRIAGE, "expires_at": "2027-03-01T00:00:00Z"},
    "backwards": {**TRIAGE, "expires_at": "2026-11-19T00:00:00Z"},
    "unknown role": {**TRIAGE, "approver_role": "CFO"},
    "bad quarter": {**TRIAGE, "quarter": "Q1-2027"},
    "bad amount": {**TRIAGE, "max_claimed_saving": 0},
    "bool amount": {**TRIAGE, "max_claimed_saving": True},
    "number as text": {**TRIAGE, "approver": 7},
    "extra key": {**TRIAGE, "note": "x"},
    "missing key": {k: v for k, v in TRIAGE.items() if k != "reason"},
    "bad instant": {**TRIAGE, "approved_at": "2026-11-20"},
    "formula reason": {**TRIAGE, "reason": "=HYPERLINK(1) and enough words to pass"},
    "control character": {**TRIAGE, "reason": "Pilot evidence is due\u0007 in January 2027."},
    "no real cap": {**TRIAGE, "max_claimed_saving": "1e999999"},
    "too many places": {**TRIAGE, "max_claimed_saving": "1e-50000000"},  # (#230 m-2)
    "21 places": {**TRIAGE, "max_claimed_saving": "0.000000000000000000001"},
    "21 places, inner zeros": {**TRIAGE, "max_claimed_saving": "0.000000000000000000101"},
    "21 places above 1": {**TRIAGE, "max_claimed_saving": "999999999.999999999999999999991"},
    **{  # the Unicode line separators (#197 m-1)
        f"U+{ord(c):04X}": {**TRIAGE, "reason": f"Pilot evidence is due{c} in January 2027."}
        for c in "\u0085\u2028\u2029"
    },
}


@pytest.mark.parametrize("entry", REFUSED.values(), ids=list(REFUSED))
def test_ov05_a_bad_override_is_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], entry: dict[str, object]
) -> None:
    code, out = run(tmp_path, [entry])
    assert code == 30
    assert "REFUSE overrides.toml override 1" in capsys.readouterr().out
    assert not out.exists()


PLACES = ["1e-50000000", "0.000000000000000000001", "0.000000000000000000101",
          "999999999.999999999999999999991"]  # fmt: skip


@pytest.mark.parametrize("cap", PLACES)
def test_ov05e_a_cap_with_too_many_places_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], cap: str
) -> None:
    assert run(tmp_path, [{**TRIAGE, "max_claimed_saving": cap}])[0] == 30
    assert "20 decimal places" in capsys.readouterr().out  # (#232 m-4)


@pytest.mark.parametrize("digits", ["1" * 5000, "0x" + "f" * 5000])
def test_ov05f_a_huge_integer_cap_is_a_refusal_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], digits: str
) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    text = toml([TRIAGE]).replace("max_claimed_saving = 4", f"max_claimed_saving = {digits}")
    (rules / "overrides.toml").write_text(text, encoding="utf-8")
    code, out = run(tmp_path, None)
    assert code == 30  # (#232 m-5)
    assert "REFUSE overrides.toml" in capsys.readouterr().out
    assert not out.exists()


def test_ov05b_a_repeated_override_and_a_bad_file_are_refusals(tmp_path: Path) -> None:
    assert run(tmp_path, [TRIAGE, TRIAGE])[0] == 30
    (tmp_path / "rules" / "overrides.toml").write_text("override = 3\n", encoding="utf-8")
    args = ["check", str(QS / "plan.csv"), "--cards", str(QS / "cards"), "--rules",
            str(tmp_path / "rules"), "--as-of", AS_OF, "--out", str(tmp_path / "o2")]  # fmt: skip
    assert main(args) == 30


def test_ov05c_a_link_to_a_missing_overrides_file_is_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    (rules / "overrides.toml").symlink_to(tmp_path / "gone.toml")  # (#226 pm-1)
    code, out = run(tmp_path, None)
    assert code == 30
    assert "REFUSE overrides.toml" in capsys.readouterr().out
    assert not out.exists()


def test_ov05d_a_link_to_a_real_overrides_file_is_read(tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    real = tmp_path / "kept.toml"
    real.write_text(toml([TRIAGE]), encoding="utf-8")
    (rules / "overrides.toml").symlink_to(real)  # (#230 m-1)
    code, out = run(tmp_path, None)
    assert code == 20
    (moved,) = rows(out / "overridden_claims.csv")
    assert moved["work_stream"] == "triage"


def test_ov06_a_stale_overridden_file_is_removed(tmp_path: Path) -> None:
    assert run(tmp_path, [TRIAGE])[0] == 20
    out = tmp_path / "out"
    assert (out / "overridden_claims.csv").exists()
    (tmp_path / "rules" / "overrides.toml").unlink()
    assert run(tmp_path, None)[0] == 20
    assert not (out / "overridden_claims.csv").exists()


def test_ov07_another_block_on_the_claim_keeps_it_blocked(tmp_path: Path) -> None:
    clerk = {**TRIAGE, "rule_id": "R-EXP-01", "work_stream": "reconciliation",
             "job_family": "clerk", "max_claimed_saving": 2}  # fmt: skip
    code, out = run(tmp_path, [clerk])
    assert code == 20
    (moved,) = rows(out / "overridden_claims.csv")
    assert moved["rule_id"] == "R-EXP-01"
    left = [r["rule_id"] for r in rows(out / "blocked_claims.csv") if r["job_family"] == "clerk"]
    assert left == ["R-EVID-01"]  # still blocked: an override clears one rule, not the claim
    blocked = (out / "blocked_claims.html").read_text(encoding="utf-8").split("<h2>")[3]
    assert "reconciliation/clerk" in blocked  # listed under the blocks, not only as overridden


def test_ov08_live_from_approved_at_and_the_receipt_hashes_the_overridden_csv(
    tmp_path: Path,
) -> None:
    code, out = run(tmp_path, [{**TRIAGE, "approved_at": AS_OF}])  # approved at as_of is live
    assert code == 20
    (moved,) = rows(out / "overridden_claims.csv")
    assert moved["max_claimed_saving"] == "4"
    receipt = json.loads((out / "receipt.json").read_text())
    digest = hashlib.sha256((out / "overridden_claims.csv").read_bytes()).hexdigest()
    assert receipt["outputs"]["overridden_claims.csv"].endswith(digest)
    assert any(k.endswith("overrides.toml") for k in receipt["inputs"])
    page = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert "overridden_claims.csv" in page
    assert "for a claim of at most 4" in page


CAPS = [
    (1e9, "1000000000"),
    ("1e9", "1000000000"),
    (4.0, "4"),
    (4.125, "4.125"),
    ("4.50", "4.5"),
    ("999999999.99999999999999999999", "999999999.99999999999999999999"),
    ("4.5000000000000000000000000000000", "4.5"),  # trailing zeros are not places
    (4.35, "4.35"),  # a float is read by its short text (#232 m-3)
]  # (#228 m-1)


@pytest.mark.parametrize(("cap", "shown"), CAPS)
def test_ov09_a_cap_shows_its_exact_value_without_an_exponent(
    tmp_path: Path, cap: object, shown: str
) -> None:
    code, out = run(tmp_path, [{**TRIAGE, "max_claimed_saving": cap}])
    assert code == 20
    (moved,) = rows(out / "overridden_claims.csv")
    assert moved["max_claimed_saving"] == shown  # (#197 m-2)
    page = (out / "blocked_claims.html").read_text(encoding="utf-8")
    assert f"for a claim of at most {shown}:" in page


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("x = " + "[" * 3000 + "]" * 3000, "(nested too deeply)"),
        ("x = " + "1" * 5000, "(an integer too large to read)"),
    ],
)
def test_ov05g_an_unreadable_overrides_file_is_named_in_words(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str, words: str
) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    (rules / "overrides.toml").write_text(text + "\n", encoding="utf-8")
    code, out = run(tmp_path, None)
    assert code == 30
    assert f"not readable TOML {words}" in capsys.readouterr().out  # (#236 fix check m-7)
    assert not out.exists()
