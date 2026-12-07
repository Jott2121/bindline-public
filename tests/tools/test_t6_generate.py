"""The T6(i) defect-plan generator, registry and rules folder (`docs/t6/t6i-generator-design.md`).
IDs TG-01..TG-08. Development seeds only, below 5000 (design, Tests)."""

import csv
import json
import shutil
import tomllib
from decimal import Decimal
from pathlib import Path

import pytest
from tools.t6 import generate

from bindline.cards.model import FROZEN_OWNERS
from bindline.cli import main
from bindline.gate.adapter import chosen
from bindline.gate.registry import (
    load_cards,
    load_events,
    load_frontier_settings,
    load_rules,
    load_task_map,
)
from bindline.gate.run import utc_instant

T6 = Path(__file__).resolve().parents[2] / "tools" / "t6"
SEEDS = range(1101, 1151)  # one run's worth: j = 1 to 50


def gate(plan: Path, rules: Path, out: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    args = ["check", str(plan), "--cards", str(T6 / "registry"), "--rules", str(rules),
            "--as-of", generate.AS_OF, "--out", str(out)]  # fmt: skip
    code = main(args)
    return code, capsys.readouterr().out


def cited(out: Path) -> list[tuple[str, tuple[str, ...]]]:
    with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
        keys = ("bu", "region", "work_stream", "job_family", "quarter")
        return [(r["severity"], tuple(r[k] for k in keys)) for r in csv.DictReader(f)]


def test_tg01_the_same_seed_gives_the_same_bytes() -> None:
    first = [generate.build(s) for s in (1103, 1117, 1144)]
    assert [generate.build(s) for s in (1144, 1117, 1103)][::-1] == first
    assert generate.build(1103) != generate.build(1203)


def test_tg02_seed_to_class_is_fixed_and_other_seeds_are_refused() -> None:
    assert [generate.class_of(s) for s in (1101, 1105, 1106, 1140, 1141, 1150)] == [1, 1, 2, 8,
                                                                                  0, 0]  # fmt: skip
    for seed in (1100, 1151, 1199):
        with pytest.raises(ValueError, match="seed mod 100"):
            generate.class_of(seed)


@pytest.mark.parametrize("seed", SEEDS)
def test_tg03_the_gate_catches_each_plant_and_passes_each_clean_plan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], seed: int
) -> None:
    plan, truth_bytes = generate.build(seed)
    truth = json.loads(truth_bytes)
    (tmp_path / "plan.csv").write_bytes(plan)
    code, said = gate(tmp_path / "plan.csv", T6 / "rules", tmp_path / "out", capsys)
    planted = {tuple(p) for p in truth["planted"]}
    if truth["expected"] == "REFUSE":
        (line,) = truth["lines"]
        assert code == 30
        assert f"REFUSE line {line} column claim_owner" in said
        return
    found = cited(tmp_path / "out")
    if truth["expected"] == "PASS":
        assert (code, found) == (0, [])
        assert "no findings" in said
        return
    assert code == (20 if truth["expected"] == "BLOCK" else 10)
    assert any(s == truth["expected"] and k in planted for s, k in found)  # the catch
    assert {k for _s, k in found} == planted  # exactly what G-3 cites (Fable #204 m-1)


def test_tg04_every_rule_passes_its_pass_fixture_and_fires_on_its_fail_fixture(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = (T6 / "rules" / "t6.toml").read_text(encoding="utf-8")
    rules = tomllib.loads(text)["rule"]
    assert [r["check"] for r in rules] == ["not_expired", "grade_supports", "single_claim",
            "queue_region", "conserves", "boundary_stable", "cell_size_at_least",
            "demand_basis_graded"]  # fmt: skip  # no G-08, no G-10 (design, Part 3)
    for rule in rules:
        folder = tmp_path / rule["id"]
        shutil.copytree(T6 / "rules", folder)
        block = text.split("[[rule]]")[1:][rules.index(rule)]
        (folder / "t6.toml").write_text("[[rule]]" + block, encoding="utf-8")
        passing, failing = (folder / f for f in rule["fixtures"])
        assert gate(passing, folder, tmp_path / "pass" / rule["id"], capsys)[0] == 0
        fired = 20 if rule["severity"] == "BLOCK" else 10
        assert gate(failing, folder, tmp_path / "fail" / rule["id"], capsys)[0] == fired
        with (tmp_path / "fail" / rule["id"] / "blocked_claims.csv").open(encoding="utf-8") as f:
            assert {r["rule_id"] for r in csv.DictReader(f)} == {rule["id"]}


def test_tg05_the_registry_and_the_generator_agree() -> None:
    cards = load_cards(T6 / "registry")
    assert load_task_map(T6 / "rules" / "task_classes.toml") == generate.STREAMS
    for kind, ids in generate.CARDS.items():
        assert {cards[i].task_class for i in ids.values()} == set(generate.STREAMS.values()), kind
    assert generate._owners() == set(FROZEN_OWNERS)
    # the generator's own pool mapping reads what the gate's adapter reads (Fable #204 m-3)
    assert load_frontier_settings(T6 / "rules" / "frontier.toml") == (
        Decimal(str(generate.HOURS)),
        None,
    )
    events = load_events(T6 / "registry" / "events.csv")
    assert events == {}
    picked = chosen(cards, events, utc_instant(generate.AS_OF))
    assert {t: c.card_id for t, c in picked.items()} == generate.CARDS["live"]
    assert {r.id for r in load_rules(T6 / "rules")} >= {"R-QUE-01", "R-SPLIT-01"}


def test_tg06_the_predicates_catch_a_plant_that_is_not_there() -> None:
    plan, truth = generate.build(1141)  # clean
    rows = list(csv.DictReader(plan.decode().splitlines()))
    fake = json.loads(truth) | {"class": 1, "planted": [[*[rows[1][k] for k in (
        "bu", "region", "work_stream", "job_family")], "2027-Q1"]]}  # fmt: skip
    with pytest.raises(generate.GeneratorBugError, match="shows"):
        generate.check(rows, fake)
    rows[1]["headcount"] = "9"
    with pytest.raises(generate.GeneratorBugError):
        generate.check(rows, json.loads(truth))


def test_tg07_the_command_writes_one_folder_per_seed_and_refuses_bad_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    seeds = tmp_path / "seeds.txt"
    seeds.write_text("1101\n1150\n", encoding="utf-8")
    out = tmp_path / "plans"
    assert generate.main(["--seeds", str(seeds), "--out", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["1101", "1150"]
    assert (out / "1101" / "plan.csv").read_bytes() == generate.build(1101)[0]
    assert generate.main(["--seeds", str(seeds), "--out", str(out)]) == 2  # not empty
    monkeypatch.setattr(generate, "DEV_LIMIT", 1150)  # no scored seed is written (#205 B-7)
    for bad in ("1100\n", "1101\n1101\n", "1150\n"):  # bad j, repeated, not a development seed
        seeds.write_text(bad, encoding="utf-8")
        assert generate.main(["--seeds", str(seeds), "--out", str(tmp_path / "x")]) == 2
    seeds.write_text("1101\n", encoding="utf-8")
    (tmp_path / "file").write_text("", encoding="utf-8")
    assert generate.main(["--seeds", str(seeds), "--out", str(tmp_path / "file")]) == 2
    assert "usage" in capsys.readouterr().out


def test_tg08_every_development_seed_of_ten_blocks_builds() -> None:
    for hundred in range(12, 22):  # totality: check never raises (Fable #204 m-6)
        for j in range(1, 51):
            generate.build(hundred * 100 + j)
