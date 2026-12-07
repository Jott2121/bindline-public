"""Tests for src/bindline/gate/headline.py, IDs GH-01..GH-05 (`docs/gate/design.md`, G-4).

Cards are the committed synthetic examples: C-0001 LAB `recon.faulted` (live 2026-10-20 to
2027-01-18), C-0003 PRIOR `ticket.triage`. No T5 or T6 seed.
"""

import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from bindline.gate.checks import Context, evaluate
from bindline.gate.headline import dispositions, page, totals
from bindline.gate.plan import OPTIONAL, REQUIRED, parse_plan
from bindline.gate.registry import Rule, load_cards
from bindline.gate.run import check

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "cards"
CARDS = load_cards(EXAMPLES)
MAP = {"intake": "recon.faulted", "triage": "ticket.triage"}
HEADER = list(REQUIRED + OPTIONAL)
AS_OF = datetime(2026, 11, 1, tzinfo=UTC)


def row(**cells: str) -> list[str]:
    base = dict.fromkeys(HEADER, "") | {"row_type": "cell", "bu": "BU1", "region": "EU",
            "quarter": "2027-Q1", "unit": "FTE", "claimed_saving": "0"}  # fmt: skip
    return [(base | cells)[h] for h in HEADER]


def claim(ws: str, jf: str, saving: str, card: str, **extra: str) -> list[str]:
    cells = {"work_stream": ws, "job_family": jf, "headcount": "20", "baseline": "20",
             "claimed_saving": saving, "claim_owner": "BU-OPS", "claim_type": "hours-capacity",
             "card_ids": card}  # fmt: skip
    return row(**(cells | extra))


def total(head: str, saving: str) -> list[str]:
    return row(row_type="bu_total", region="*", work_stream="*", job_family="*",
               headcount=head, baseline=head, claimed_saving=saving)  # fmt: skip


def ctx(rows: list[list[str]]) -> Context:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([HEADER, *rows])
    return Context(parse_plan(out.getvalue().encode()), CARDS, {}, MAP, AS_OF)


def rule(check: str, severity: str = "BLOCK", citation: str = "policy 3") -> Rule:
    return Rule(f"R-HEAD-{len(check):02d}", "FPA", "s", citation, severity, check, {})


RULES = [rule("grade_supports"), rule("cell_size_at_least"), rule("demand_basis_graded", "FLAG")]
# line 2 total; 3 synthetic (C-0001 is a synthetic LAB card); 4 blocked (PRIOR, load-bearing);
# 5 flagged (PRIOR demand basis); 6 unevidenced (0.1 of 10.1 is under 5%); 7 a sub-floor cell
# that line 8 claims in
PLAN = [
    total("111", "10.1"),
    claim("intake", "a", "3", "C-0001"),
    claim("triage", "b", "3", "C-0003"),
    claim("intake", "c", "2", "C-0001", claim_type="fte-reduction", demand_basis="C-0003"),
    claim("triage", "d", "0.1", "C-0003"),
    claim("intake", "e", "2", "C-0001", headcount="6", baseline="6", saved_in="BU1/EU/intake/f"),
    row(work_stream="intake", job_family="f", headcount="5", baseline="5"),  # F-2: not 0
]


def test_gh01_each_claim_gets_exactly_one_disposition() -> None:
    context = ctx(PLAN)
    found = evaluate(context, RULES)
    assert dispositions(context, found) == {
        3: "synthetic", 4: "blocked", 5: "flagged", 6: "unevidenced", 7: "blocked",
    }  # fmt: skip
    ((group, sums),) = totals(context, found).items()
    assert group == ("2027-Q1", "BU1", "BU-OPS")
    assert sums == {"claimed": Decimal("10.1"), "blocked": Decimal("5"),
                    "flagged": Decimal("2"), "supported": Decimal("0"),
                    "synthetic": Decimal("3"), "unevidenced": Decimal("0.1")}  # fmt: skip


def test_gh02_g07_blocks_the_claim_not_the_cell_it_names() -> None:
    """Line 3's cell is under the floor and line 4 claims in it; line 3 claims in line 5's cell."""
    rows = [total("46", "2"),
            claim("intake", "a", "1", "C-0001", headcount="6", baseline="6",
                  saved_in="BU1/EU/intake/c"),
            claim("intake", "b", "1", "C-0001", saved_in="BU1/EU/intake/a"),
            row(work_stream="intake", job_family="c", headcount="20", baseline="20")]  # fmt: skip
    context = ctx(rows)
    (found,) = evaluate(context, [rule("cell_size_at_least")])
    assert [r.line for r in found.rows] == [4, 3]
    assert dispositions(context, [found]) == {3: "synthetic", 4: "blocked"}


def test_gh03_the_page_leads_with_totals_and_lists_what_clears_each_block() -> None:
    context = ctx(PLAN)
    text = page(context, evaluate(context, RULES), "2026-11-01T00:00:00Z", "abc").decode()
    assert text.index("Claimed savings by quarter") < text.index("what would clear each block")
    assert "attach a live LAB or FIELD card of task class ticket.triage" in text
    assert "claim on a cell of at least 10 people" in text
    for name in ("blocked", "flagged", "synthetic", "unevidenced"):
        assert f'<i class="{name}" style="width:' in text
    assert 'style="width:49.50%"' in text  # 5 of 10.1 blocked
    assert "<script" not in text
    assert "http" not in text


def test_gh04_free_text_from_a_rules_file_is_escaped() -> None:
    context = ctx(PLAN)
    hostile = [rule("grade_supports", citation='<script>alert("x")</script> & co')]
    text = page(context, evaluate(context, hostile), "2026-11-01T00:00:00Z", "abc").decode()
    assert "<script" not in text
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; co" in text


def test_gh05_a_run_writes_the_page_and_its_hash_is_in_the_receipt(tmp_path: Path) -> None:
    cards, rules = tmp_path / "cards", tmp_path / "rules"
    cards.mkdir()
    for path in EXAMPLES.glob("*.json"):
        (cards / path.name).write_bytes(path.read_bytes())
    (cards / "events.csv").write_text("event,instant\n", encoding="utf-8")
    rules.mkdir()
    for name in ("pass.csv", "fail.csv"):
        (rules / name).write_text("x\n", encoding="utf-8")
    (rules / "task_classes.toml").write_text(
        '[work_streams]\nintake = "recon.faulted"\ntriage = "ticket.triage"\n', encoding="utf-8"
    )
    (rules / "fpa.toml").write_text(
        '[[rule]]\nid = "R-EVID-01"\nowner = "FPA"\nstatement = "s"\ncitation = "c"\n'
        'severity = "BLOCK"\ncheck = "grade_supports"\nparams = {}\n'
        'fixtures = ["pass.csv", "fail.csv"]\n',
        encoding="utf-8",
    )
    plan = io.StringIO()
    csv.writer(plan, lineterminator="\n").writerows([HEADER, *PLAN])
    (tmp_path / "plan.csv").write_text(plan.getvalue(), encoding="utf-8")
    assert check(tmp_path / "plan.csv", cards, rules, AS_OF, tmp_path / "out") == 20
    html = (tmp_path / "out" / "blocked_claims.html").read_bytes()
    receipt = json.loads((tmp_path / "out" / "receipt.json").read_text())
    assert receipt["outputs"]["blocked_claims.html"] == hashlib.sha256(html).hexdigest()
    assert receipt["run_id"].encode() in html
