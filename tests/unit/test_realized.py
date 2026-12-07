"""Money units and claimed against realized savings (`bindline realized`). IDs RZ-01..RZ-05,
with RZ-01b and RZ-01c. All data is synthetic; no T5 or T6 seed."""

import csv
import shutil
from pathlib import Path

import pytest

from bindline.cli import main
from bindline.gate.plan import PlanRefused, parse_plan

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
HEAD = "bu,region,work_stream,job_family,quarter,unit,realized_saving\n"


def run(tmp_path: Path, actuals: Path, plan: Path = QS / "plan.csv") -> tuple[int, Path]:
    out = tmp_path / "out"
    return main(["realized", str(plan), "--actuals", str(actuals), "--out", str(out)]), out


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_rz01_each_claim_gets_its_status_and_the_summary_its_share(tmp_path: Path) -> None:
    code, out = run(tmp_path, QS / "actuals.csv")
    assert code == 0
    status = {(r["work_stream"], r["job_family"], r["plan_line"]): r["status"]
              for r in rows(out / "realized.csv")}  # fmt: skip
    assert status == {
        ("pr-review", "engineer", "5"): "short",
        ("reconciliation", "analyst", "3"): "ambiguous",  # two claims land on this cell
        ("reconciliation", "analyst", "10"): "ambiguous",
        ("reconciliation", "clerk", "7"): "missing",
        ("reconciliation", "intern", "8"): "missing",
        ("reconciliation", "lead", "4"): "met",
        ("reconciliation", "senior-analyst", "9"): "met",
        ("reconciliation", "supervisor", ""): "not_in_plan",  # the plan has no such cell
        ("triage", "agent", "6"): "missing",
    }
    (total,) = rows(out / "realized_summary.csv")
    assert (total["claimed"], total["claimed_with_actuals"], total["realized"]) == ("17", "6", "5")
    assert (total["share_of_reported"], total["realized_of_claimed"]) == ("0.8333", "0.2941")
    assert [total[k] for k in ("claims", "met", "short", "missing", "ambiguous")] == [
        "8", "2", "1", "3", "2"]  # fmt: skip
    by_line = {r["plan_line"]: r for r in rows(out / "realized.csv")}
    assert (by_line["10"]["claim_cell"], by_line["10"]["cell_realized"]) == (
        "FIN-OPS/EU/reconciliation/manager",
        "2.5",
    )  # the ambiguous cell's figure still shows
    assert by_line["10"]["realized"] == ""


def test_rz01b_a_plan_cell_with_no_claim_is_unclaimed(tmp_path: Path) -> None:
    plan = tmp_path / "plan.csv"
    text = (
        (QS / "plan.csv")
        .read_text(encoding="utf-8")
        .replace(",135,FTE,135,17,", ",140,FTE,140,17,")
    )
    plan.write_text(text + "cell,FIN-OPS,EU,reconciliation,supervisor,2027-Q1,5,FTE,5,0,,,,,,,,\n",
                    encoding="utf-8")  # fmt: skip
    code, out = run(tmp_path, QS / "actuals.csv", plan=plan)
    assert code == 0
    found = [r["status"] for r in rows(out / "realized.csv") if r["job_family"] == "supervisor"]
    assert found == ["unclaimed"]


def test_rz01c_a_cell_the_plan_has_only_in_another_quarter_is_not_in_plan(tmp_path: Path) -> None:
    actuals = tmp_path / "actuals.csv"
    text = (QS / "actuals.csv").read_text(encoding="utf-8")
    actuals.write_text(text + "FIN-OPS,EU,reconciliation,lead,2027-Q2,FTE,9\n", encoding="utf-8")
    code, out = run(tmp_path, actuals)
    assert code == 0
    lead = {r["quarter"]: (r["status"], r["realized"])
            for r in rows(out / "realized.csv") if r["job_family"] == "lead"}  # fmt: skip
    assert lead == {"2027-Q1": ("met", "2"), "2027-Q2": ("not_in_plan", "9")}  # (#202 m-1)
    (total,) = rows(out / "realized_summary.csv")
    assert (total["quarter"], total["realized"]) == ("2027-Q1", "5")  # Q2's 9 is in no claim


def test_rz02_a_currency_plan_runs_and_two_units_are_refused() -> None:
    usd = (QS / "plan.csv").read_text(encoding="utf-8").replace(",FTE,", ",USD,")
    assert parse_plan(usd.encode()).unit == "USD"
    lines = usd.splitlines()
    lines[2] = lines[2].replace(",USD,", ",EUR,")
    with pytest.raises(PlanRefused, match="a plan has one unit"):
        parse_plan(("\n".join(lines) + "\n").encode())
    with pytest.raises(PlanRefused, match="unit"):
        parse_plan(usd.replace(",USD,", ",usd,").encode())


def test_rz03_the_gate_checks_a_currency_plan_as_it_does_an_fte_plan(tmp_path: Path) -> None:
    plan = tmp_path / "plan.csv"
    plan.write_text((QS / "plan.csv").read_text(encoding="utf-8").replace(",FTE,", ",USD,"),
                    encoding="utf-8")  # fmt: skip
    args = ["check", str(plan), "--cards", str(QS / "cards"), "--rules", str(QS / "rules"),
            "--as-of", "2026-12-01T00:00:00Z", "--out", str(tmp_path / "out")]  # fmt: skip
    assert main(args) == 20
    assert {r["unit"] for r in rows(tmp_path / "out" / "blocked_claims.csv")} == {"USD"}
    assert "Amounts in USD." in (tmp_path / "out" / "blocked_claims.html").read_text("utf-8")


REFUSED = {
    "header": "bu,quarter,realized_saving\nFIN-OPS,2027-Q1,1\n",
    "other unit": HEAD + "FIN-OPS,EU,reconciliation,lead,2027-Q1,USD,2\n",
    "repeated": HEAD + "FIN-OPS,EU,reconciliation,lead,2027-Q1,FTE,2\n"
                       "FIN-OPS,EU,reconciliation,lead,2027-Q1,FTE,1\n",
    "amount": HEAD + "FIN-OPS,EU,reconciliation,lead,2027-Q1,FTE,-2\n",
    "quarter": HEAD + "FIN-OPS,EU,reconciliation,lead,2027Q1,FTE,2\n",
    "code": HEAD + "FIN OPS,EU,reconciliation,lead,2027-Q1,FTE,2\n",
    "fields": HEAD + "FIN-OPS,EU,reconciliation,lead,2027-Q1,FTE\n",
}  # fmt: skip


@pytest.mark.parametrize("text", REFUSED.values(), ids=list(REFUSED))
def test_rz04_a_bad_actuals_file_is_refused_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    actuals = tmp_path / "actuals.csv"
    actuals.write_text(text, encoding="utf-8")
    code, out = run(tmp_path, actuals)
    assert code == 30
    assert "REFUSE" in capsys.readouterr().out
    assert not out.exists()


def test_rz05_a_refused_plan_or_missing_file_is_exit_30(tmp_path: Path) -> None:
    assert run(tmp_path, tmp_path / "missing.csv")[0] == 30
    bad = tmp_path / "plan.csv"
    shutil.copy(QS / "plan.csv", bad)
    bad.write_text(bad.read_text(encoding="utf-8").replace(",FTE,", ",fte,", 1), encoding="utf-8")
    assert run(tmp_path, QS / "actuals.csv", plan=bad)[0] == 30
