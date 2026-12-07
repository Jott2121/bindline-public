"""Pre-registered tests for `bindline cards validate` and the card schema (PR-09a). C-08..C-10.

Committed before the code they test. C-08a and C-08b are the plan's W1-22 acceptance commands.
"""

import json
from pathlib import Path

import jsonschema
import pytest

from bindline import cli
from tools import gen_schema

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples" / "cards"
ALL = [str(EXAMPLES / f"C-000{i}.json") for i in (1, 2, 3)]


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[str]]:
    code = cli.main(["cards", "validate", *args])
    return code, capsys.readouterr().out.splitlines()


def test_c08a_all_examples_active_on_oct_25(capsys: pytest.CaptureFixture[str]) -> None:
    code, lines = run(capsys, *ALL, "--as-of", "2026-10-25T00:00:00Z", "--expect-status", "ACTIVE")
    assert code == 0
    assert [line.split()[:2] for line in lines] == [["OK", "ACTIVE"]] * 3


def test_c08b_c0002_not_yet_valid_the_second_before(capsys: pytest.CaptureFixture[str]) -> None:
    c2 = str(EXAMPLES / "C-0002.json")
    code, lines = run(
        capsys, c2, "--as-of", "2026-10-24T23:59:59Z", "--expect-status", "NOT_YET_VALID"
    )
    assert code == 0
    assert lines[0].split()[:2] == ["OK", "NOT_YET_VALID"]
    code, _ = run(capsys, c2, "--as-of", "2026-10-24T23:59:59Z", "--expect-status", "ACTIVE")
    assert code == 1


def test_c08c_without_expect_status_any_valid_card_exits_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, lines = run(capsys, *ALL, "--as-of", "2026-10-21T00:00:00Z")
    assert code == 0
    assert [line.split()[:2] for line in lines] == [
        ["OK", "ACTIVE"],
        ["OK", "NOT_YET_VALID"],
        ["OK", "ACTIVE"],
    ]


def test_c08d_invalid_and_unreadable_files_exit_one(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    doc = json.loads((EXAMPLES / "C-0001.json").read_text(encoding="utf-8"))
    doc["owner_role"] = "Jane Doe"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(doc), encoding="utf-8")
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    missing = tmp_path / "missing.json"
    code, lines = run(
        capsys, str(bad), str(broken), str(missing), "--as-of", "2026-10-25T00:00:00Z"
    )
    assert code == 1
    assert lines[0].startswith("INVALID V-03:")
    assert lines[1].startswith("INVALID PARSE:")
    assert lines[2].startswith("INVALID PARSE:")


def test_c08e_a_naive_as_of_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["cards", "validate", ALL[0], "--as-of", "2026-10-25T00:00:00"])
    assert exc.value.code == 2
    assert "as-of" in capsys.readouterr().err


def test_c09_committed_schema_matches_the_model() -> None:
    committed = (REPO / "schemas" / "card.v0.schema.json").read_text(encoding="utf-8")
    assert gen_schema.render() == committed
    assert gen_schema.main(["--check"]) == 0


def test_c10_schema_accepts_the_examples_and_names_validator_only_rules() -> None:
    schema = json.loads((REPO / "schemas" / "card.v0.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    for path in ALL:
        jsonschema.validate(json.loads(Path(path).read_text(encoding="utf-8")), schema)
    assert "validator-only" in schema["description"]
    for rule in ("V-05b", "V-06", "V-07", "V-08", "V-09", "V-10", "V-11", "V-11b", "V-12", "V-13"):
        assert rule in schema["description"]
