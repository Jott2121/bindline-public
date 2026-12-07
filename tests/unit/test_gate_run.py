"""Tests for src/bindline/gate/run.py and `bindline check`, IDs GN-01..GN-14 (design G-4, G-5).

Every input is written in a temporary folder from the committed example cards; no T5 or T6 seed.
"""

import csv
import hashlib
import io
import json
import shutil
from pathlib import Path

import pytest

from bindline.cli import main
from bindline.gate.checks import evaluate
from bindline.gate.plan import OPTIONAL, REQUIRED

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "cards"
HEADER = list(REQUIRED + OPTIONAL)
RULES = """
[[rule]]
id = "R-EVID-01"
owner = "FPA"
statement = "A load-bearing claim needs a live LAB or FIELD card."
citation = "AI-claims policy section 3"
severity = "BLOCK"
check = "grade_supports"
params = {}
fixtures = ["pass.csv", "fail.csv"]

[[rule]]
id = "R-DEM-01"
owner = "FPA"
statement = "An FTE claim whose demand basis is PRIOR is flagged."
citation = "ADR-0002"
severity = "FLAG"
check = "demand_basis_graded"
params = {}
fixtures = ["pass.csv", "fail.csv"]
"""


def row(**cells: str) -> list[str]:
    base = dict.fromkeys(HEADER, "") | {"region": "EU", "quarter": "2027-Q1", "unit": "FTE"}
    return [(base | cells)[h] for h in HEADER]


def claim(ws: str, card: str, **extra: str) -> list[str]:
    cells = {"row_type": "cell", "bu": "BU1", "work_stream": ws, "job_family": "analyst",
             "headcount": "20", "baseline": "20", "claimed_saving": "3", "claim_owner": "BU-OPS",
             "claim_type": "hours-capacity", "card_ids": card}  # fmt: skip
    return row(**(cells | extra))


def setup(tmp: Path, claim_row: list[str]) -> list[str]:
    cards, rules = tmp / "cards", tmp / "rules"
    shutil.copytree(EXAMPLES, cards)
    (cards / "events.csv").write_text("event,instant\n", encoding="utf-8")
    rules.mkdir()
    (rules / "fpa.toml").write_text(RULES, encoding="utf-8")
    (rules / "task_classes.toml").write_text(
        '[work_streams]\nintake = "recon.faulted"\ntriage = "ticket.triage"\n', encoding="utf-8"
    )
    for name in ("pass.csv", "fail.csv"):
        (rules / name).write_text("x\n", encoding="utf-8")
    total = row(row_type="bu_total", bu="BU1", region="*", work_stream="*", job_family="*",
                headcount="20", baseline="20", claimed_saving="3")  # fmt: skip
    plan = io.StringIO()
    csv.writer(plan, lineterminator="\n").writerows([HEADER, total, claim_row])
    (tmp / "plan.csv").write_text(plan.getvalue(), encoding="utf-8")
    return [str(tmp / "plan.csv"), "--cards", str(cards), "--rules", str(rules),
            "--as-of", "2026-11-01T00:00:00Z"]  # fmt: skip


def lines(out: Path) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO((out / "blocked_claims.csv").read_text())))


def test_gn01_clean_flagged_and_blocked_exit_codes(tmp_path: Path) -> None:
    cases = [
        (claim("intake", "C-0001"), 0, []),
        (claim("intake", "C-0001", claim_type="fte-reduction", demand_basis="C-0003"), 10,
         ["R-DEM-01"]),
        (claim("triage", "C-0003"), 20, ["R-EVID-01"]),
    ]  # fmt: skip
    for index, (claim_row, code, rule_ids) in enumerate(cases):
        tmp = tmp_path / str(index)
        tmp.mkdir()
        args = setup(tmp, claim_row)
        assert main(["check", *args, "--out", str(tmp / "out")]) == code
        assert [line["rule_id"] for line in lines(tmp / "out")] == rule_ids


def test_gn02_a_block_line_cites_rule_cell_card_grade_and_expiry(tmp_path: Path) -> None:
    """Invariant viii: rule id, citation, cell, card, grade and expiry on the line."""
    args = setup(tmp_path, claim("triage", "C-0003"))
    main(["check", *args, "--out", str(tmp_path / "out")])
    (line,) = lines(tmp_path / "out")
    assert (line["rule_citation"], line["bu"], line["work_stream"]) == (
        "AI-claims policy section 3", "BU1", "triage",
    )  # fmt: skip
    assert (line["card_id"], line["grade"], line["expires_at"]) == (
        "C-0003", "PRIOR", "2027-04-01T00:00:00Z",
    )  # fmt: skip
    assert line["to_clear"] == "attach a live LAB or FIELD card of task class ticket.triage"


def test_gn03_a_refusal_writes_nothing_and_exits_30(tmp_path: Path) -> None:
    args = setup(tmp_path, claim("intake", "C-0001", claim_owner="Jane Smith"))
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert not (tmp_path / "out").exists()


def test_gn04_row_order_leaves_every_output_byte_identical(tmp_path: Path) -> None:
    """Invariant i, for runs into an empty --out."""
    args = setup(tmp_path, claim("triage", "C-0003"))
    main(["check", *args, "--out", str(tmp_path / "a")])
    plan = tmp_path / "plan.csv"
    head, *body = plan.read_text().splitlines()
    plan.write_text("\n".join([head, *body[::-1]]) + "\n", encoding="utf-8")
    main(["check", *args, "--out", str(tmp_path / "b")])
    for name in ("blocked_claims.csv", "blocked_claims.html", "receipt.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_gn05_a_rerun_into_the_same_folder_chains_its_receipt(tmp_path: Path) -> None:
    args = setup(tmp_path, claim("intake", "C-0001"))
    out = tmp_path / "out"
    main(["check", *args, "--out", str(out)])
    first = (out / "receipt.json").read_bytes()
    assert json.loads(first)["previous"] is None
    main(["check", *args, "--out", str(out)])
    assert (
        json.loads((out / "receipt.json").read_text())["previous"]
        == hashlib.sha256(first).hexdigest()
    )
    with pytest.raises(SystemExit):
        main(["check", *args[:-2], "--as-of", "2026-11-01", "--out", str(out)])


def test_gn06_a_missing_bu_total_line_names_its_bu_and_quarter(tmp_path: Path) -> None:
    """Fable B1 on #76: the G-05 line carries the BU-quarter in its cell columns."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    plan = tmp_path / "plan.csv"
    head, _total, body = plan.read_text().splitlines()
    plan.write_text(f"{head}\n{body}\n", encoding="utf-8")
    rules = tmp_path / "rules" / "fpa.toml"
    rules.write_text(RULES.replace("grade_supports", "conserves"), encoding="utf-8")
    main(["check", *args, "--out", str(tmp_path / "out")])
    line = next(r for r in lines(tmp_path / "out") if r["rule_id"] == "R-EVID-01")
    assert (line["bu"], line["region"], line["quarter"]) == ("BU1", "*", "2027-Q1")


def test_gn07_lone_cr_line_endings_keep_invariant_i(tmp_path: Path) -> None:
    """Fable B2 on #76: a CR-only plan hashes the same in any row order."""
    args = setup(tmp_path, claim("triage", "C-0003"))
    plan = tmp_path / "plan.csv"
    head, *body = plan.read_text().splitlines()
    plan.write_bytes("\r".join([head, *body]).encode() + b"\r")
    main(["check", *args, "--out", str(tmp_path / "a")])
    plan.write_bytes("\r".join([head, *body[::-1]]).encode() + b"\r")
    main(["check", *args, "--out", str(tmp_path / "b")])
    for name in ("blocked_claims.csv", "blocked_claims.html", "receipt.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_gn08_bad_out_and_as_of_are_usage_errors_not_tracebacks(tmp_path: Path) -> None:
    """Fable m1, m3 and m4 on #76: exit 2, and nothing half-written."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    (tmp_path / "file").write_text("x", encoding="utf-8")
    (tmp_path / "dir" / "receipt.json").mkdir(parents=True)
    for out in (tmp_path / "file", tmp_path / "dir", tmp_path / "cards" / "out"):
        assert main(["check", *args, "--out", str(out)]) == 2
    assert not (tmp_path / "dir" / "blocked_claims.csv").exists()
    for instant in ("2026-11-01T02:00:00+02:00", "2026-11-01T00:00:00+00:00", "20261101T000000Z"):
        with pytest.raises(SystemExit) as usage:  # argparse's usage error, exit 2
            main(["check", *args[:-1], instant, "--out", str(tmp_path / "o")])
        assert usage.value.code == 2


def test_gn09_a_hidden_rules_file_is_not_read_and_the_receipt_hashes_the_frontier(
    tmp_path: Path,
) -> None:
    """Fable deep dive: a dotfile in --rules must not change a verdict unhashed. The hidden
    file holds R-DEM-01, which fires on this claim (GN-01): read, it would make the exit 10."""
    split = RULES.index('\n[[rule]]\nid = "R-DEM-01"')
    args = setup(tmp_path, claim("intake", "C-0001", claim_type="fte-reduction",
                                 demand_basis="C-0003"))  # fmt: skip
    (tmp_path / "rules" / "fpa.toml").write_text(RULES[:split], "utf-8")
    (tmp_path / "rules" / ".extra.toml").write_text(RULES[split:], "utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 0
    assert lines(tmp_path / "out") == []
    receipt = json.loads((tmp_path / "out" / "receipt.json").read_text())
    assert {"frontier/model.py", "frontier/spike.py"} <= set(receipt["gate_source"])
    assert not any(".extra" in name for name in receipt["inputs"])


@pytest.mark.parametrize("bad", ["plan", "events"])
def test_gn10_a_file_the_csv_reader_cannot_parse_is_a_refusal_not_a_traceback(
    tmp_path: Path, bad: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fable deep dive: invariant (vii) holds for csv.Error (a field over the reader's limit)."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    huge = '"' + "x" * 200_000 + '"'
    if bad == "events":
        (tmp_path / "cards" / "events.csv").write_text(f"event,instant\n{huge},x\n", "utf-8")
    else:
        text = (tmp_path / "plan.csv").read_text("utf-8")
        (tmp_path / "plan.csv").write_text(text + huge + "\n", "utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert "field larger than field limit" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()


def test_gn11_an_input_changed_during_the_run_is_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fable deep dive: the receipt must hash the bytes that were judged."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    real = evaluate

    def touching(*a: object, **k: object) -> object:
        (tmp_path / "rules" / "fpa.toml").write_text(RULES + "\n", "utf-8")
        (tmp_path / "cards" / "events.csv").write_text("event,instant\n\n", "utf-8")
        return real(*a, **k)  # type: ignore[arg-type]

    monkeypatch.setattr("bindline.gate.run.evaluate", touching)
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert "changed during the run: cards/events.csv, rules/fpa.toml" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("hours", "code"),
    [("inf", 30), ("nan", 30), ("1" + "0" * 400, 30), ("1e307", 30), ("2208.001", 30),
     ("0", 30), ("-1", 30), ("true", 30), ("2208", 0), ("0.5", 0)],
)  # fmt: skip
def test_gn12_the_hours_setting_is_a_quarters_hours_or_refused(
    tmp_path: Path, hours: str, code: int
) -> None:
    """Fable on #131: above 92 x 24 hours a quarter, or not a number, is refused, not a crash."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    (tmp_path / "rules" / "frontier.toml").write_text(f"hours_per_fte_quarter = {hours}\n")
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == code


def test_gn13_a_plan_that_is_not_utf8_is_refused_through_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fable on #131: invariant (vii) through `bindline check`, not only `parse_plan`."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    plan = tmp_path / "plan.csv"
    plan.write_bytes(b"\xff\xfe" + plan.read_bytes())
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert "not UTF-8" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()


def test_gn14_r2_a_claim_above_its_cells_baseline_exits_30(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """R-2 (red-team ledger): a claim of 500 FTE on a cell whose baseline is 20 is refused."""
    args = setup(tmp_path, claim("intake", "C-0001", claimed_saving="500"))
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert not (tmp_path / "out").exists()
    assert "more than the baseline 20 of its saved_in cell" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("cards/C-0001.json", "{not json"),
        ("rules/fpa.toml", "[[rule]]\nid = \n"),
        ("cards/events.csv", "event,instant\nexpire C-0001,yesterday\n"),
        ("rules/task_classes.toml", "[work_streams]\nintake = 7\n"),
    ],
    ids=["card", "rules", "events", "task-classes"],
)
def test_gn15_r7_one_malformed_input_file_exits_30_with_no_verdict_lines(
    tmp_path: Path, path: str, text: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """R-7 (red-team ledger): invariant (vii)'s property test covers plan values only, so each
    other input the gate reads is broken once here, through `bindline check`. The refusal must
    name the broken file and print no verdict line, so a refusal for another reason cannot pass
    (#252 review)."""
    args = setup(tmp_path, claim("intake", "C-0001"))
    (tmp_path / path).write_text(text, encoding="utf-8")
    assert main(["check", *args, "--out", str(tmp_path / "out")]) == 30
    assert not (tmp_path / "out").exists()
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("REFUSE") and Path(path).name in line for line in lines), lines
    assert all(line.startswith("REFUSE") for line in lines), lines  # no verdict line
