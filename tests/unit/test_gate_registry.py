"""Tests for src/bindline/gate/registry.py, IDs GR-01..GR-19 (`docs/gate/design.md`, G-1).

Cards are the committed synthetic fixtures under tests/fixtures/cards/good; every other input is
written in a temporary folder.
"""

import json
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from bindline.cards.model import Card
from bindline.gate.registry import (
    InputRefused,
    Problem,
    fired_for,
    load_cards,
    load_events,
    load_rules,
    load_task_map,
    wilson,
)

GOOD = Path(__file__).resolve().parents[1] / "fixtures" / "cards" / "good"
RULE = """
[[rule]]
id = "R-EVID-01"
owner = "FPA"
statement = "A cited card must be live at the as-of instant."
citation = "AI-claims policy section 3"
severity = "BLOCK"
check = "not_expired"
params = {}
fixtures = ["pass.csv", "fail.csv"]
"""


def wheres(error: pytest.ExceptionInfo[InputRefused]) -> set[tuple[str, str]]:
    return {(p.path, p.where) for p in error.value.problems}


def test_gr01_the_good_fixtures_load_by_card_id(tmp_path: Path) -> None:
    for path in GOOD.glob("*.json"):
        shutil.copy(path, tmp_path)
    cards = load_cards(tmp_path)
    assert sorted(cards) == sorted(
        json.loads(p.read_text())["card_id"] for p in GOOD.glob("*.json")
    )


def test_gr02_v14_a_repeated_card_id_is_refused(tmp_path: Path) -> None:
    source = next(GOOD.glob("hosted-known.json"))
    shutil.copy(source, tmp_path / "a.json")
    shutil.copy(source, tmp_path / "b.json")
    (tmp_path / "c.json").write_text("{}", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_cards(tmp_path)
    assert ("b.json", "V-14") in wheres(refused)
    assert any(p.path == "c.json" for p in refused.value.problems)


def test_gr03_est_n_a_wilson_interval_must_match_its_n(tmp_path: Path) -> None:
    low, high = wilson(0.72, 100)
    assert (round(low, 2), round(high, 2)) == (0.63, 0.80)
    card = json.loads((GOOD / "hosted-known.json").read_text())
    card["metrics"]["success_at_80"]["n"] = 1000  # the same interval claimed from 10x the trials
    (tmp_path / "inflated.json").write_text(json.dumps(card), encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_cards(tmp_path)
    assert wheres(refused) == {("inflated.json", "EST-N")}


def test_gr04_events_and_the_earliest_instant_after_measurement(tmp_path: Path) -> None:
    path = tmp_path / "events.csv"
    path.write_text(
        "event,instant\n"
        "performer_version_change,2026-12-01T00:00:00Z\n"
        "performer_version_change,2026-10-01T00:00:00Z\n"
        "performer_version_change,2026-11-01T00:00:00Z\n",
        encoding="utf-8",
    )
    events = load_events(path)
    card = Card.model_validate_json((GOOD / "hosted-known.json").read_text())  # measured 10-20
    assert fired_for(card, events) == {
        "performer_version_change": datetime(2026, 11, 1, tzinfo=UTC)
    }
    path.write_text("event,instant\nmeteor,2026-11-01T00:00:00Z\nprotocol_change,2026-11-01\n")
    with pytest.raises(InputRefused) as refused:
        load_events(path)
    assert wheres(refused) == {("events.csv", "line 2"), ("events.csv", "line 3")}


def test_gr05_the_task_class_map_names_frozen_classes_only(tmp_path: Path) -> None:
    path = tmp_path / "task_classes.toml"
    path.write_text('[work_streams]\nclaims-intake = "ticket.triage"\n', encoding="utf-8")
    assert load_task_map(path) == {"claims-intake": "ticket.triage"}
    path.write_text('[work_streams]\npayroll = "hr.payroll"\n', encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_task_map(path)
    assert wheres(refused) == {("task_classes.toml", "payroll")}


def test_gr06_a_rule_loads_with_every_field(tmp_path: Path) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text(RULE, encoding="utf-8")
    (tmp_path / "task_classes.toml").write_text("[work_streams]\n", encoding="utf-8")
    (rule,) = load_rules(tmp_path)
    assert (rule.id, rule.owner, rule.severity, rule.check) == (
        "R-EVID-01", "FPA", "BLOCK", "not_expired",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('owner = "FPA"', 'owner = "Jane"'),
        ('severity = "BLOCK"', 'severity = "WARN"'),
        ('check = "not_expired"', 'check = "llm_judge"'),
        ('citation = "AI-claims policy section 3"', 'citation = " "'),
        ('fixtures = ["pass.csv", "fail.csv"]', 'fixtures = ["pass.csv", "missing.csv"]'),
        ("params = {}", 'params = "none"'),
        ("params = {}", "params = {}\nweight = 2"),
    ],
)
def test_gr07_each_bad_rule_field_is_refused(tmp_path: Path, old: str, new: str) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text(RULE.replace(old, new), encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    assert ("fpa.toml", "rule 1") in wheres(refused)
    (tmp_path / "fpa.toml").write_text(RULE, encoding="utf-8")
    (tmp_path / "hr.toml").write_text(RULE, encoding="utf-8")
    with pytest.raises(InputRefused) as repeated:
        load_rules(tmp_path)
    assert ("rules", "R-EVID-01") in wheres(repeated)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('id = "R-EVID-01"', "id = 7"),
        ('id = "R-EVID-01"', 'id = "R EVID 01"'),
        ('["pass.csv", "fail.csv"]', '["../outside.csv", "fail.csv"]'),
        ('["pass.csv", "fail.csv"]', '["pass.csv", "pass.csv"]'),
        ('["pass.csv", "fail.csv"]', '["pass.csv", "fpa.toml"]'),
    ],
)
def test_gr08_rule_ids_and_fixtures_are_strict(tmp_path: Path, old: str, new: str) -> None:
    """Fable m-1 and m-2 on #72: an id format, and two distinct CSV fixtures inside the folder."""
    rules = tmp_path / "rules"
    rules.mkdir()
    for name in ("pass.csv", "fail.csv"):
        (rules / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "outside.csv").write_text("x\n", encoding="utf-8")
    (rules / "fpa.toml").write_text(RULE.replace(old, new), encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(rules)
    assert ("fpa.toml", "rule 1") in wheres(refused)


def test_gr09_bad_files_are_refused_not_crashed(tmp_path: Path) -> None:
    """Fable m-3, m-5 and m-6 on #72: every bad input is an InputRefused naming its file."""
    cases: list[tuple[Callable[[], object], str]] = [
        (lambda: load_rules(tmp_path), str(tmp_path)),  # no rules at all
        (lambda: load_cards(tmp_path / "missing"), str(tmp_path / "missing")),
        (lambda: load_events(tmp_path / "events.csv"), "events.csv"),
        (lambda: load_task_map(tmp_path / "task_classes.toml"), "task_classes.toml"),
    ]
    for call, name in cases:
        with pytest.raises(InputRefused) as refused:
            call()
        assert name in {p.path for p in refused.value.problems}
    (tmp_path / "task_classes.toml").write_text("[work_streams\n", encoding="utf-8")
    (tmp_path / "bad.toml").write_bytes(b"\xff\xfe")
    (tmp_path / "list.toml").write_text("rule = [1]\n", encoding="utf-8")
    with pytest.raises(InputRefused):
        load_task_map(tmp_path / "task_classes.toml")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    assert {"bad.toml", "list.toml"} <= {p.path for p in refused.value.problems}


@pytest.mark.parametrize(
    "instant",
    ["20261101T000000Z", "2026-11-01T00:00Z", "2026-11-01 00:00:00Z", "2026-11-01T00:00:00.000Z"],
)
def test_gr10_event_instants_use_common_1s_form(tmp_path: Path, instant: str) -> None:
    """Fable m-4 on #72: only YYYY-MM-DDTHH:MM:SSZ."""
    path = tmp_path / "events.csv"
    path.write_text(f"event,instant\nprotocol_change,{instant}\n", encoding="utf-8")
    with pytest.raises(InputRefused):
        load_events(path)
    path.write_text("event,instant\nprotocol_change,2026-11-01T00:00:00Z,x\n", encoding="utf-8")
    with pytest.raises(InputRefused):
        load_events(path)


@pytest.mark.parametrize(
    "fixtures", ["7", "true", '["pass.csv", "nul\\u0000.csv"]', '["link.csv", "fail.csv"]']
)
def test_gr11_odd_fixture_values_are_refused_not_crashed(tmp_path: Path, fixtures: str) -> None:
    """Fable m-1 and m-2 on #73: non-list fixtures, NUL names and a .csv link to a .toml."""
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "link.csv").symlink_to(tmp_path / "fpa.toml")
    rule = RULE.replace('fixtures = ["pass.csv", "fail.csv"]', f"fixtures = {fixtures}")
    (tmp_path / "fpa.toml").write_text(rule, encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    assert ("fpa.toml", "rule 1") in wheres(refused)


def test_gr12_every_bad_card_is_listed_and_a_missing_rules_folder_is_named(tmp_path: Path) -> None:
    """Fable m-4 and m-5 on #73."""
    (tmp_path / "a.json").write_bytes(b"\xff\xfe")
    (tmp_path / "b.json").write_text("{}", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_cards(tmp_path)
    assert {"a.json", "b.json"} <= {p.path for p in refused.value.problems}
    with pytest.raises(InputRefused, match="no such rules folder"):
        load_rules(tmp_path / "missing")


def test_gr13_a_huge_integer_in_a_rules_file_is_a_refusal(tmp_path: Path) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text(RULE + "x = " + "1" * 5000 + "\n", encoding="utf-8")
    (tmp_path / "task_classes.toml").write_text("[work_streams]\n", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:  # a ValueError in tomllib (#232 m-5)
        load_rules(tmp_path)
    assert wheres(refused) == {("fpa.toml", "")}
    (why,) = [p.reason for p in refused.value.problems]
    assert why == "not TOML: an integer too large to read"  # not Python's hint (#235 m-4)


HOSTILE = {
    "a huge hex integer": "x = 0x" + "f" * 5000,  # loads, then cannot be printed (#235 m-1)
    "deep nesting": "x = " + "[" * 3000 + "]" * 3000,  # RecursionError (#235 m-2)
}


@pytest.mark.parametrize("text", HOSTILE.values(), ids=list(HOSTILE))
def test_gr14_a_hostile_rules_or_task_file_is_a_refusal(tmp_path: Path, text: str) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "task_classes.toml").write_text("[work_streams]\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text(RULE + text + "\n", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    assert wheres(refused) == {("fpa.toml", "")}
    path = tmp_path / "task_classes.toml"
    path.write_text("[work_streams]\ntriage = " + text.split(" = ", 1)[1] + "\n", encoding="utf-8")
    with pytest.raises(InputRefused):
        load_task_map(path)


def test_gr15_an_unknown_rule_key_is_shortened_in_the_refusal(tmp_path: Path) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "task_classes.toml").write_text("[work_streams]\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text(RULE + "k" * 5000 + " = 1\n", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    (why,) = [p.reason for p in refused.value.problems]
    assert why == "k" * 40 + "... is not a rule field"  # (#235 m-7)


def test_gr16_a_toml_syntax_error_keeps_its_own_text(tmp_path: Path) -> None:
    for name in ("pass.csv", "fail.csv"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    (tmp_path / "task_classes.toml").write_text("[work_streams]\n", encoding="utf-8")
    (tmp_path / "fpa.toml").write_text("x = \n", encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_rules(tmp_path)
    (why,) = [p.reason for p in refused.value.problems]
    assert why.startswith("not TOML: Invalid value")  # tomllib's words, not ours (#236 m-2)


def test_gr17_a_wilson_n_too_large_for_a_float_is_refused_not_a_crash(tmp_path: Path) -> None:
    card = json.loads((GOOD / "hosted-known.json").read_text())
    card["metrics"]["success_at_80"]["n"] = 10**400  # no float holds it (#236 m-4)
    (tmp_path / "huge.json").write_text(json.dumps(card), encoding="utf-8")
    with pytest.raises(InputRefused) as refused:
        load_cards(tmp_path)
    assert wheres(refused) == {("huge.json", "EST-N")}
    assert "n is too large" in str(refused.value)


def test_gr18_a_refuse_line_cuts_a_long_key_and_reason() -> None:
    line = str(Problem("f.toml", "k" * 5000, "r" * 5000))
    assert line == f"REFUSE f.toml {'k' * 80}...: {'r' * 500}..."  # (#236 m-5)
    assert str(Problem("f.toml", "", "short")) == "REFUSE f.toml -: short"


def test_gr19_a_bootstrap_estimate_is_never_put_through_wilson(tmp_path: Path) -> None:
    card = json.loads((GOOD / "hosted-known.json").read_text())
    est = card["metrics"]["success_at_80"]
    est |= {"ci_method": "bootstrap-percentile", "n": 10**400}  # no float holds n (#237 m-1)
    (tmp_path / "boot.json").write_text(json.dumps(card), encoding="utf-8")
    assert list(load_cards(tmp_path)) == [card["card_id"]]
