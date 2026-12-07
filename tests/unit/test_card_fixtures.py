"""Card fixtures (plan §3.7, PR-09b): good ones exit 0; each bad/V-*.json exits 1 naming its rule.

There is one bad fixture per week-1 rule V-01 to V-13, plus V-05b and V-11b. V-14 is M8. F-04 and
F-05 assert stage 2's exit lines (docs/roadmap.md, "M2 Card schema and validator").
"""

import json
import re
from pathlib import Path

import jsonschema
import pytest

from bindline import cli

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures" / "cards"
GOOD = sorted((FIXTURES / "good").glob("*.json"))
BAD = sorted((FIXTURES / "bad").glob("V-*.json"))
WEEK_ONE_RULES = {f"V-{n:02d}" for n in range(1, 14)} | {"V-05b", "V-11b"}
AS_OF = "2026-10-25T00:00:00Z"


def test_f01_every_week_one_rule_has_exactly_one_bad_fixture() -> None:
    rules = [re.match(r"(V-\d{2}b?)-", p.name)[1] for p in BAD]  # type: ignore[index]
    assert sorted(rules) == sorted(WEEK_ONE_RULES)
    assert {p.name for p in GOOD} >= {
        "lab-version-unknown.json",
        "hosted-known.json",
        "field-oss-population.json",
    }


@pytest.mark.parametrize("path", GOOD, ids=[p.stem for p in GOOD])
def test_f02_good_fixtures_exit_zero(capsys: pytest.CaptureFixture[str], path: Path) -> None:
    assert cli.main(["cards", "validate", str(path), "--as-of", AS_OF]) == 0
    assert capsys.readouterr().out.startswith("OK ")


@pytest.mark.parametrize("path", BAD, ids=[p.stem for p in BAD])
def test_f03_each_bad_fixture_exits_one_naming_its_rule(
    capsys: pytest.CaptureFixture[str], path: Path
) -> None:
    rule = path.name.split("-", 2)[0] + "-" + path.name.split("-", 2)[1]
    assert cli.main(["cards", "validate", str(path), "--as-of", AS_OF]) == 1
    assert capsys.readouterr().out.startswith(f"INVALID {rule}:")


def test_f04_schema_carries_grades_expiry_receipt_and_sampling_protocol_hash() -> None:
    schema = json.loads((REPO / "schemas" / "card.v0.schema.json").read_text(encoding="utf-8"))
    top, provenance = schema["properties"], schema["$defs"]["Provenance"]["properties"]
    assert top["grade"]["enum"] == ["PRIOR", "FIELD-OSS", "LAB", "FIELD"]
    assert {"expires_at", "expiry_events"} <= set(top)
    assert {"grade", "expires_at"} <= set(schema["required"])
    assert {"receipt_hash", "sampling_protocol_hash"} <= set(provenance)


def test_f05_m2_exit_accepts_three_good_and_rejects_three_bad(
    capsys: pytest.CaptureFixture[str],
) -> None:
    schema = json.loads((REPO / "schemas" / "card.v0.schema.json").read_text(encoding="utf-8"))
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in GOOD]
    for doc in docs:
        jsonschema.validate(doc, schema)
    assert len(GOOD) >= 3
    assert all(doc["is_synthetic"] for doc in docs)
    assert "FIELD-OSS" in {doc["grade"] for doc in docs}
    good = [str(p) for p in GOOD]
    assert (
        cli.main(["cards", "validate", *good, "--as-of", AS_OF, "--expect-status", "ACTIVE"]) == 0
    )
    assert [line.split()[:2] for line in capsys.readouterr().out.splitlines()] == [
        ["OK", "ACTIVE"]
    ] * len(GOOD)
    assert cli.main(["cards", "validate", *map(str, BAD), "--as-of", AS_OF]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(BAD) >= 3
    assert len(lines) == len(BAD)
    assert all(line.startswith("INVALID V-") for line in lines)
