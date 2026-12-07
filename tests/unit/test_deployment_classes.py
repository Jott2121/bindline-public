"""A deployment's own task classes (A-0006 Change 7) and owner roles. IDs DC-01..DC-16, with
DC-02b. All data is synthetic; no T5 or T6 seed. The frozen lists stay closed:
`tests/unit/test_vocab_sync.py` keeps checking them."""

import csv
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bindline.cards import classes, model, validate
from bindline.cards.classes import Vocabulary
from bindline.cli import main
from bindline.gate.plan import PlanRefused, parse_plan
from bindline.gate.registry import (
    InputRefused,
    load_cards,
    load_rules,
    load_task_map,
    load_vocabulary,
)

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
AS_OF = "2026-12-01T00:00:00Z"
DECLARED = {"ap.invoice-match": True, "hr.onboarding-pack": False}
CLASSES = """
[classes]
"ap.invoice-match" = { sampling_protocol = true }
"hr.onboarding-pack" = { sampling_protocol = false }
"""
OWNER_ROLES = """
[owner_roles]
AP-OPS = "accounts payable operations"
"""


def lab(task: str, *, protocol: bool = True, card_id: str = "C-0005") -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((QS / "cards" / "C-0001.json").read_text(encoding="utf-8"))
    doc["task_class"], doc["card_id"] = task, card_id
    if not protocol:
        del doc["provenance"]["sampling_protocol_hash"]
    return doc


def rule(doc: dict[str, Any], declared: dict[str, bool] | None = DECLARED) -> str:
    vocab = None if declared is None else Vocabulary(declared)
    return validate.check_text(json.dumps(doc), vocab).rule


def test_dc01_parse_reads_each_declared_class_and_its_protocol_flag() -> None:
    table = {"ap.invoice-match": {"sampling_protocol": True},
             "hr.onboarding-pack": {"sampling_protocol": False}}  # fmt: skip
    assert classes.parse(table) == (DECLARED, [])
    assert classes.parse({}) == ({}, [])


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ({"recon.faulted": {"sampling_protocol": False}}, "recon.faulted"),  # frozen
        ({"ap": {"invoice-match": {"sampling_protocol": True}}}, "ap"),  # unquoted dotted key
        ({"AP.match": {"sampling_protocol": True}}, "AP.match"),
        ({"a.b.c.d.e": {"sampling_protocol": True}}, "a.b.c.d.e"),
        ({"ap.match": {}}, "ap.match"),
        ({"ap.match": {"sampling_protocol": "yes"}}, "ap.match"),
        ({"ap.match": {"sampling_protocol": 1}}, "ap.match"),
        ({"ap.match": {"sampling_protocol": True, "grade": "LAB"}}, "ap.match"),
        ({"ap.match": True}, "ap.match"),
        (["ap.match"], "classes"),
    ],
)
def test_dc02_parse_refuses_frozen_names_bad_names_and_bad_flags(table: object, key: str) -> None:
    found, problems = classes.parse(table)
    assert key not in found
    assert [k for k, _ in problems] == [key]


def test_dc02b_parse_caps_the_number_of_classes() -> None:
    many = {f"x.c{i}": {"sampling_protocol": False} for i in range(classes.MAX_CLASSES + 1)}
    assert [k for k, _ in classes.parse(many)[1]] == ["classes"]
    assert classes.parse(dict(list(many.items())[:-1]))[1] == []


def test_dc03_a_declared_class_validates_only_with_its_declaration() -> None:
    doc = lab("ap.invoice-match")
    assert rule(doc) == "OK"
    assert rule(doc, None) == "V-03"
    assert rule(doc, {"ap.other": True}) == "V-03"
    assert rule(lab("not-dotted"), {"not-dotted": True}) == "V-03"  # never a class name
    with pytest.raises(ValueError, match="V-03"):  # no context: the frozen five only
        model.Card.model_validate_json(json.dumps(doc))


def field(task: str, *, protocol: bool) -> dict[str, Any]:
    doc = lab(task, protocol=protocol)  # a LAB card needs the hash anyway (V-08)
    doc["grade"] = "FIELD"
    doc["provenance"] = {"receipt_hash": "sha256:" + "a" * 64, "org_scope": "BU-OPS/invoices"}
    if protocol:
        doc["provenance"]["sampling_protocol_hash"] = "sha256:" + "b" * 64
    return doc


def test_dc04_v12_follows_the_declared_flag_and_a_frozen_class_keeps_its_own() -> None:
    assert rule(field("ap.invoice-match", protocol=False)) == "V-12"
    assert rule(field("ap.invoice-match", protocol=True)) == "OK"
    assert rule(field("hr.onboarding-pack", protocol=False)) == "OK"
    assert rule(field("recon.faulted", protocol=False), {"recon.faulted": False}) == "V-12"
    assert rule(lab("ap.invoice-match", protocol=False)) == "V-08"


def test_dc05_a_declared_class_card_is_never_field_oss() -> None:
    doc: dict[str, Any] = json.loads((QS / "cards" / "C-0002.json").read_text(encoding="utf-8"))
    assert rule(doc) == "OK"  # the frozen FIELD-OSS card as shipped
    doc["task_class"] = "ap.invoice-match"
    assert rule(doc) == "V-15"


def test_dc06_the_version_unknown_rule_applies_to_a_declared_class() -> None:
    doc = lab("ap.invoice-match")
    doc["performer"]["version"], doc["performer"]["version_status"] = None, "unknown"
    found = validate.check_text(json.dumps(doc), Vocabulary(DECLARED)).card
    assert found is not None
    assert model.effective_grade(found) == "PRIOR"


def write(folder: Path, text: str) -> Path:
    path = folder / "task_classes.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_dc07_the_rules_folder_declares_classes_the_map_and_cards_may_use(tmp_path: Path) -> None:
    path = write(tmp_path, '[work_streams]\ninvoices = "ap.invoice-match"\n' + CLASSES)
    assert load_vocabulary(path) == Vocabulary(DECLARED)
    assert load_task_map(path) == {"invoices": "ap.invoice-match"}
    cards = tmp_path / "cards"
    cards.mkdir()
    (cards / "C-0005.json").write_text(json.dumps(lab("ap.invoice-match")), encoding="utf-8")
    assert list(load_cards(cards, load_vocabulary(path))) == ["C-0005"]
    with pytest.raises(InputRefused, match="V-03"):
        load_cards(cards)
    undeclared = write(tmp_path, '[work_streams]\ninvoices = "ap.invoice-match"\n')
    with pytest.raises(InputRefused, match="invoices"):
        load_task_map(undeclared)
    other = write(tmp_path, '[work_streams]\ninvoices = "ap.other"\n' + CLASSES)
    with pytest.raises(InputRefused, match="invoices"):  # declared, but not this class
        load_task_map(other)
    for bad in ('[work_streams]\nx = ["a.b"]\n', "[work_streams]\nx = 3\n"):
        with pytest.raises(InputRefused, match="x"):  # refused, never a TypeError
            load_task_map(write(tmp_path, bad))
    with pytest.raises(InputRefused, match=r"recon\.faulted"):
        load_vocabulary(write(tmp_path, '[work_streams]\n[classes]\n"recon.faulted" = '
                                      '{ sampling_protocol = false }\n'))  # fmt: skip


def quickstart_with_invoices(
    tmp_path: Path, *, declare: bool, owner: str = "BU-OPS"
) -> tuple[Path, Path, Path]:
    root = tmp_path / "qs"
    shutil.copytree(QS, root)
    task_map = root / "rules" / "task_classes.toml"
    text = task_map.read_text(encoding="utf-8").replace(
        "[work_streams]\n", '[work_streams]\ninvoices = "ap.invoice-match"\n'
    )
    task_map.write_text(text + (CLASSES + OWNER_ROLES if declare else ""), encoding="utf-8")
    (root / "cards" / "C-0005.json").write_text(json.dumps(lab("ap.invoice-match")), "utf-8")
    plan = root / "plan.csv"
    rows = plan.read_text(encoding="utf-8").splitlines()
    rows[1] = rows[1].replace(",135,FTE,135,17,", ",145,FTE,145,18,")
    rows.append(f"cell,FIN-OPS,EU,invoices,clerk,2027-Q1,10,FTE,10,1,{owner},hours-capacity,"
                "C-0005,,,,,")  # fmt: skip
    plan.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return plan, root / "cards", root / "rules"


def test_dc08_the_gate_supports_a_claim_on_a_declared_class(tmp_path: Path) -> None:
    plan, cards, rules = quickstart_with_invoices(tmp_path, declare=True)
    out = tmp_path / "out"
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of", AS_OF]
    assert main([*args, "--out", str(out)]) == 20  # the quickstart's own blocks remain
    with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
        found = list(csv.DictReader(f))
    assert len(found) == 9  # QS-01's findings, and none on the invoices row
    assert not any("invoices" in ",".join(row.values()) for row in found)
    plan, cards, rules = quickstart_with_invoices(tmp_path / "undeclared", declare=False)
    assert main([*args[:1], str(plan), "--cards", str(cards), "--rules", str(rules),
                 "--as-of", AS_OF, "--out", str(tmp_path / "out2")]) == 30  # fmt: skip


def test_dc09_cards_validate_takes_the_declaration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    card = tmp_path / "C-0005.json"
    card.write_text(json.dumps(lab("ap.invoice-match")), encoding="utf-8")
    declared = write(tmp_path, "[work_streams]\n" + CLASSES)
    base = ["cards", "validate", str(card), "--as-of", AS_OF]
    assert main([*base, "--task-classes", str(declared)]) == 0
    assert main(base) == 1
    assert "INVALID V-03" in capsys.readouterr().out
    bad = write(tmp_path, '[classes]\n"recon.faulted" = { sampling_protocol = true }\n')
    with pytest.raises(SystemExit) as exc:
        main([*base, "--task-classes", str(bad)])
    assert exc.value.code == 2
    with pytest.raises(SystemExit):
        main([*base, "--task-classes", str(tmp_path / "missing.toml")])


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ({"FPA": "planning"}, "FPA"),  # frozen
        ({"ap-ops": "payables"}, "ap-ops"),
        ({"A": "payables"}, "A"),
        ({"AP-OPERATIONS-AND-TREASURY": "payables"}, "AP-OPERATIONS-AND-TREASURY"),
        ({"AP-OPS": ""}, "AP-OPS"),
        ({"AP-OPS": "  "}, "AP-OPS"),
        ({"AP-OPS": 3}, "AP-OPS"),
        (["AP-OPS"], "owner_roles"),
    ],
)
def test_dc10_owner_roles_refuse_frozen_codes_bad_codes_and_empty_definitions(
    table: object, key: str
) -> None:
    owners, problems = classes.parse_owners(table)
    assert owners == frozenset()
    assert [k for k, _ in problems] == [key]
    assert classes.parse_owners({"AP-OPS": "payables", "TALENT": "talent acquisition"}) == (
        frozenset({"AP-OPS", "TALENT"}),
        [],
    )
    many = {f"R{i}": "a role" for i in range(classes.MAX_OWNERS + 1)}
    assert [k for k, _ in classes.parse_owners(many)[1]] == ["owner_roles"]


def test_dc11_a_card_may_name_a_declared_owner_role_only_with_the_declaration() -> None:
    doc = lab("recon.faulted")
    doc["owner_role"] = "AP-OPS"
    owners = Vocabulary(owners=frozenset({"AP-OPS"}))
    assert validate.check_text(json.dumps(doc), owners).rule == "OK"
    assert validate.check_text(json.dumps(doc)).rule == "V-03"
    doc["owner_role"] = "ap-ops"  # never a role code
    assert validate.check_text(json.dumps(doc), Vocabulary(owners=frozenset({"ap-ops"}))).rule == (
        "V-03"
    )


def test_dc12_a_plan_claim_may_name_a_declared_owner_role(tmp_path: Path) -> None:
    plan, _, _ = quickstart_with_invoices(tmp_path, declare=True, owner="AP-OPS")
    data = plan.read_bytes()
    assert any(r.claim_owner == "AP-OPS" for r in parse_plan(data, frozenset({"AP-OPS"})).rows)
    with pytest.raises(PlanRefused, match="claim_owner"):
        parse_plan(data)


def test_dc13_a_rule_may_name_a_declared_owner_role(tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    fpa = rules / "fpa.toml"
    fpa.write_text(fpa.read_text(encoding="utf-8").replace('owner = "FPA"', 'owner = "AP-OPS"', 1),
                   encoding="utf-8")  # fmt: skip
    assert "AP-OPS" in {r.owner for r in load_rules(rules, frozenset({"AP-OPS"}))}
    with pytest.raises(InputRefused, match="owner"):
        load_rules(rules)


def test_dc14_the_gate_reads_a_declared_owner_role_end_to_end(tmp_path: Path) -> None:
    plan, cards, rules = quickstart_with_invoices(tmp_path, declare=True, owner="AP-OPS")
    out = tmp_path / "out"
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of", AS_OF]
    assert main([*args, "--out", str(out)]) == 20
    with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
        assert not any("invoices" in ",".join(row.values()) for row in csv.DictReader(f))
    (rules / "task_classes.toml").write_text(
        (rules / "task_classes.toml").read_text(encoding="utf-8").replace(OWNER_ROLES, ""),
        encoding="utf-8")  # fmt: skip
    assert main([*args, "--out", str(tmp_path / "out2")]) == 30


@pytest.mark.parametrize("owner", ['["FPA"]', "3", "true", "{ a = 1 }"])
def test_dc15_a_rule_owner_that_is_not_a_string_is_refused(tmp_path: Path, owner: str) -> None:
    rules = tmp_path / "rules"
    shutil.copytree(QS / "rules", rules)
    fpa = rules / "fpa.toml"
    fpa.write_text(fpa.read_text(encoding="utf-8").replace('owner = "FPA"', f"owner = {owner}", 1),
                   encoding="utf-8")  # fmt: skip
    with pytest.raises(InputRefused, match="owner"):
        load_rules(rules, frozenset({"AP-OPS"}))


def test_dc16_a_declared_rule_owner_runs_end_to_end(tmp_path: Path) -> None:
    plan, cards, rules = quickstart_with_invoices(tmp_path, declare=True)
    fpa = rules / "fpa.toml"
    fpa.write_text(fpa.read_text(encoding="utf-8").replace('owner = "FPA"', 'owner = "AP-OPS"', 1),
                   encoding="utf-8")  # fmt: skip
    out = tmp_path / "out"
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of", AS_OF,
            "--out", str(out)]  # fmt: skip
    assert main(args) == 20
    with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
        assert "AP-OPS" in {r["rule_owner"] for r in csv.DictReader(f)}


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("x = " + "1" * 5000, "an integer too large to read"),  # (#235 m-4)
        ("x = 0x" + "f" * 5000, "an integer too large to read"),  # (#235 m-1)
        ("x = " + "[" * 3000 + "]" * 3000, "nested too deeply"),  # (#235 m-3)
        ("x = 18446744073709551616", "an integer too large to read"),  # 2**64 (#236 m-3)
    ],
)
def test_dc17_a_hostile_task_classes_file_is_a_value_error_naming_it(
    tmp_path: Path, text: str, why: str
) -> None:
    path = tmp_path / "task_classes.toml"
    path.write_text(text + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"task_classes\.toml: cannot read as TOML") as error:
        classes.load(path)
    assert why in str(error.value)
    assert "sys.set_int_max_str_digits" not in str(error.value)


def test_dc18_a_task_classes_file_names_the_cause_it_has(tmp_path: Path) -> None:
    path = tmp_path / "task_classes.toml"
    path.write_bytes(b'x = "caf\xe9"\n')  # not UTF-8 (#236 B-1)
    with pytest.raises(ValueError, match=r"\(UnicodeDecodeError\)$"):
        classes.load(path)
    assert not classes.oversized({"x": [2**64 - 1, -(2**64) + 1]})  # the most it takes (#236 m-3)
    assert classes.oversized({"x": 2**64})
