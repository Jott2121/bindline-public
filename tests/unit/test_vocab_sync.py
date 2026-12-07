"""Pre-registered: the hand-written Literals equal the vocabulary files (plan §3.5). C-11, C-12.

The YAML files are the human-facing source; the Literals keep mypy strict. They are read here with
the standard library, in the fixed shape the files use (`entries:`, then `  - id:` items with
indented `key: value` lines), so no YAML library is needed.
"""

import re
from pathlib import Path
from typing import get_args

from bindline.cards import model

REPO = Path(__file__).resolve().parents[2]
ITEM = re.compile(r"^  - id: (\S+)$")
FIELD = re.compile(r"^    ([a-z_]+): (.+)$")


def entries(name: str) -> dict[str, dict[str, str]]:
    """{id: {key: value}} from vocab/<name>.yaml."""
    found: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    lines = (REPO / "vocab" / f"{name}.yaml").read_text(encoding="utf-8").splitlines()
    assert "entries:" in lines
    for line in lines[lines.index("entries:") + 1 :]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if item := ITEM.match(line):
            assert item[1] not in found, f"duplicate id {item[1]} in {name}.yaml"
            current = found[item[1]] = {}
        elif (field := FIELD.match(line)) and current is not None:
            current[field[1]] = field[2]
        else:
            raise AssertionError(f"{name}.yaml: unexpected line {line!r}")
    return found


def test_c11_literals_equal_the_vocabulary_files() -> None:
    assert set(get_args(model.OwnerRole)) == set(entries("owner_role"))
    assert set(get_args(model.TaskClass)) == set(entries("task_class"))
    assert set(get_args(model.Grade)) == set(entries("grade"))
    classes = entries("task_class")
    assert {
        k: v["requires_sampling_protocol"] == "true" for k, v in classes.items()
    } == model.REQUIRES_SAMPLING_PROTOCOL
    assert all(v["requires_sampling_protocol"] in {"true", "false"} for v in classes.values())
    grades = entries("grade")
    assert {k: int(v["max_horizon_days"]) for k, v in grades.items()} == model.MAX_HORIZON_DAYS
    assert tuple(sorted(grades, key=lambda g: int(grades[g]["order"]))) == model.GRADE_ORDER


def test_c12_vocabulary_ids_are_codes_and_every_entry_is_defined() -> None:
    for name in ("owner_role", "task_class", "grade"):
        for key, fields in entries(name).items():
            assert re.fullmatch(r"[A-Za-z][A-Za-z0-9.-]{1,30}", key), key
            assert "bind" not in key.lower(), "no vocabulary id names the product"
            assert fields.get("definition"), f"{name}:{key} has no definition"
    assert "LAB-HARNESS" in entries("owner_role")
    assert {"recon.faulted", "testgen.mutant"} <= set(entries("task_class"))
