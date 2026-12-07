"""Tests for examples/quickstart (QS-01, QS-02): the README's first run, and every shipped rule's
fixture pair, the quickstart's and templates/rules' (F-5). All data is synthetic; no T5 or T6
seed."""

import csv
import shutil
import tomllib
from collections import Counter
from pathlib import Path

import pytest

from bindline.cli import main

QS = Path(__file__).resolve().parents[2] / "examples" / "quickstart"
AS_OF = "2026-12-01T00:00:00Z"


def run(plan: Path, rules: Path, out: Path) -> int:
    return main(["check", str(plan), "--cards", str(QS / "cards"), "--rules", str(rules),
                 "--as-of", AS_OF, "--out", str(out)])  # fmt: skip


def test_qs01_the_quickstart_blocks_and_flags_as_the_readme_says(tmp_path: Path) -> None:
    assert run(QS / "plan.csv", QS / "rules", tmp_path / "out") == 20
    with (tmp_path / "out" / "blocked_claims.csv").open(encoding="utf-8") as f:
        found = Counter((r["severity"], r["rule_id"]) for r in csv.DictReader(f))
    assert found == {("BLOCK", "R-EVID-01"): 3, ("BLOCK", "R-DBL-01"): 2,
                     ("BLOCK", "R-EXP-01"): 1, ("BLOCK", "R-CELL-01"): 1,
                     ("FLAG", "R-DEM-01"): 1, ("FLAG", "R-SIG-01"): 1}  # fmt: skip
    assert (tmp_path / "out" / "blocked_claims.html").is_file()


TEMPLATES = QS.parents[1] / "templates" / "rules"  # the production set (F-5), same cards
FILES = ((QS / "rules", "fpa.toml", ""), (TEMPLATES, "rules.toml", "templates-"))
CASES = []
for folder, name, prefix in FILES:
    head, *blocks = (folder / name).read_text(encoding="utf-8").split("[[rule]]")
    g02 = "".join("[[rule]]" + b for b in blocks if 'check = "grade_supports"' in b)
    CASES += [pytest.param(folder, name, head + "[[rule]]" + b,
                           g02 if 'check = "evidenced_share"' in b else "",
                           id=prefix + b.split('"')[1]) for b in blocks]  # fmt: skip


@pytest.mark.parametrize(("folder", "name", "text", "beside"), CASES)
def test_qs02_each_rule_passes_its_pass_fixture_and_fires_on_its_fail_fixture(
    tmp_path: Path, folder: Path, name: str, text: str, beside: str
) -> None:
    """Each rule runs alone, except G-11, which needs its folder's G-02 rule beside it."""
    rules = tmp_path / "rules"
    shutil.copytree(folder, rules)
    (rules / name).write_text(text + beside, encoding="utf-8")
    (rule,) = tomllib.loads(text)["rule"]
    passing, failing = rule["fixtures"]
    assert run(rules / passing, rules, tmp_path / "pass") == 0
    blocked = 20 if rule["severity"] == "BLOCK" else 10
    assert run(rules / failing, rules, tmp_path / "fail") == blocked
    with (tmp_path / "fail" / "blocked_claims.csv").open(encoding="utf-8") as f:
        assert {r["rule_id"] for r in csv.DictReader(f)} == {rule["id"]}  # fires for its reason
