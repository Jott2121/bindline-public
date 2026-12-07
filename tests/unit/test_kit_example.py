"""The kit's worked plan (`examples/kit`): both pilots' cards, the plan and its rules. IDs KT-01b,
KT-02 and KT-03. All data is synthetic; no T5 or T6 seed."""

import csv
import shutil
import tomllib
from pathlib import Path

import pytest

from bindline.cli import main

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / "examples" / "kit"
AS_OF = "2026-12-01T00:00:00Z"


def test_kt01b_measure_rewrites_the_onboarding_card_byte_for_byte(tmp_path: Path) -> None:
    pilot, out = KIT / "hr-onboarding-pack", tmp_path / "C-0102.json"
    args = ["cards", "measure", str(pilot / "trials.csv"), "--protocol", str(pilot / "protocol.md"),
            "--header", str(pilot / "header.toml"), "--task-classes",
            str(KIT / "rules" / "task_classes.toml"), "--out", str(out)]  # fmt: skip
    assert main(args) == 0
    assert out.read_bytes() == (KIT / "cards" / "C-0102.json").read_bytes()


def test_kt02_the_kit_example_passes_the_gate(tmp_path: Path) -> None:
    args = ["check", str(KIT / "plan.csv"), "--cards", str(KIT / "cards"), "--rules",
            str(KIT / "rules"), "--as-of", AS_OF, "--out", str(tmp_path / "out")]  # fmt: skip
    assert main(args) == 0
    with (tmp_path / "out" / "blocked_claims.csv").open(encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == []


RULES = (KIT / "rules" / "kit.toml").read_text(encoding="utf-8")
HEAD, *BLOCKS = RULES.split("[[rule]]")


@pytest.mark.parametrize("block", BLOCKS, ids=[b.split('"')[1] for b in BLOCKS])
def test_kt03_each_kit_rule_passes_its_pass_fixture_and_fires_on_its_fail_fixture(
    tmp_path: Path, block: str
) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(KIT / "rules", rules)
    (rules / "kit.toml").write_text(HEAD + "[[rule]]" + block, encoding="utf-8")
    (rule,) = tomllib.loads(HEAD + "[[rule]]" + block)["rule"]
    passing, failing = rule["fixtures"]

    def run(plan: str, out: str) -> int:
        return main(["check", str(rules / plan), "--cards", str(KIT / "cards"), "--rules",
                     str(rules), "--as-of", AS_OF, "--out", str(tmp_path / out)])  # fmt: skip

    assert run(passing, "pass") == 0
    assert run(failing, "fail") == 20
    with (tmp_path / "fail" / "blocked_claims.csv").open(encoding="utf-8") as f:
        assert {r["rule_id"] for r in csv.DictReader(f)} == {rule["id"]}
