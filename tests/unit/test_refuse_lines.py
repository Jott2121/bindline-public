"""The REFUSE and INVALID lines stay short and print each problem once (#237 m-2, m-3, m-5).
IDs RL-01..RL-14."""

import json
from pathlib import Path

import pytest

from bindline import cli
from bindline.cards import measure, sign
from bindline.cards.classes import Vocabulary
from bindline.cards.classes import load as classes_load
from bindline.cards.text import one_line
from bindline.gate.plan import PlanRefused, Refusal, parse_plan
from bindline.gate.registry import InputRefused, Problem

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "cards"


def test_rl01_a_plan_refusal_cuts_a_long_column_and_reason() -> None:
    line = str(Refusal(2, "c" * 5000, "r" * 5000))
    assert line == f"REFUSE line 2 column {'c' * 80}...: {'r' * 500}..."
    assert str(Refusal(1, "", "short")) == "REFUSE line 1 column -: short"


def test_rl02_problems_that_differ_only_past_the_cut_print_once() -> None:
    twins = [Problem("f.toml", "k", "r" * 500 + tail) for tail in ("a", "b")]
    assert str(InputRefused(twins)).count("REFUSE") == 1
    assert len(InputRefused(twins).problems) == 2  # both kept for code that reads them (#238 m-6)
    rows = [Refusal(3, "x", "r" * 500 + tail) for tail in ("a", "b")]
    assert str(PlanRefused(rows)).count("REFUSE") == 1
    assert len(PlanRefused(rows).refusals) == 2


def test_rl03_cards_validate_cuts_a_long_message(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    doc = json.loads((EXAMPLES / "C-0001.json").read_text(encoding="utf-8"))
    doc["k" * 5000] = 1
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(doc), encoding="utf-8")
    code = cli.main(["cards", "validate", str(bad), "--as-of", "2026-10-25T00:00:00Z"])
    (line,) = capsys.readouterr().out.splitlines()
    assert code == 1
    assert line.startswith("INVALID ")
    assert f"{'k' * 80}...: " in line  # the key is cut on its own (#238 m-4)
    assert "k" * 81 not in line
    assert not line.endswith("...")  # so pydantic's words survive


def test_rl04_a_cut_is_made_only_past_the_limit() -> None:  # (#238 m-7)
    assert str(Refusal(2, "c" * 80, "r" * 500)) == f"REFUSE line 2 column {'c' * 80}: {'r' * 500}"
    assert str(Refusal(2, "c" * 81, "short")) == f"REFUSE line 2 column {'c' * 80}...: short"
    assert one_line("x" * 5, 5) == "xxxxx"
    assert one_line("x" * 6, 5) == "xxxxx..."


def test_rl05_plan_lines_print_in_line_order() -> None:  # (#238 m-8)
    text = str(PlanRefused([Refusal(10, "a", "r"), Refusal(2, "b", "r")]))
    assert text.index("line 2 ") < text.index("line 10 ")


def test_rl06_a_header_cell_with_a_newline_cannot_forge_a_line() -> None:  # (#238 m-3)
    forged = '"bu\nREFUSE line 9 column bu: forged"'
    with pytest.raises(PlanRefused) as refused:
        parse_plan((forged + ",x\n1,2\n").encode())
    lines = str(refused.value).splitlines()
    assert all(line.startswith("REFUSE line 1 column ") for line in lines)
    assert any("bu\\nREFUSE line 9" in line for line in lines)
    assert one_line("a\u2028b\x85c\x00d", 50) == "a\\u2028b\\x85c\\x00d"


def test_rl07_cards_sign_and_measure_refusals_are_bounded() -> None:  # (#238 m-1, m-2)
    doc = json.loads((EXAMPLES / "C-0001.json").read_text(encoding="utf-8"))
    doc["k" * 5000] = 1
    with pytest.raises(sign.Refused) as refused:
        sign.signed(json.dumps(doc), "iaudit-02", "IAUDIT", "2026-11-03T09:00:00Z", Vocabulary())
    assert len(str(refused.value)) < 700
    assert len(str(measure.Refused(["x" * 5000, "y\nREFUSE forged"]))) < 1300
    assert str(measure.Refused(["y\nREFUSE forged"])).count("\n") == 0


def test_rl08_a_problem_escapes_its_path_and_key() -> None:
    line = str(Problem("a\nb.toml", "k\nREFUSE x", "r"))
    assert "\n" not in line
    assert line == "REFUSE a\\nb.toml k\\nREFUSE x: r"


def test_rl09_a_task_classes_key_cannot_forge_a_line(tmp_path: Path) -> None:  # (#239 B-1)
    path = tmp_path / "tc.toml"
    path.write_text('[classes]\n"a\\nREFUSE forged.json: fine" = 1\n' + f'"{"k" * 20000}" = 1\n',
                    encoding="utf-8")  # fmt: skip
    with pytest.raises(ValueError, match=r"tc\.toml: ") as error:
        classes_load(path)
    text = str(error.value)
    assert "\n" not in text
    assert "a\\nREFUSE forged.json" in text
    assert len(text) < 1500


@pytest.mark.parametrize("command", ["sign", "validate"])
def test_rl10_cards_cli_lines_escape_a_file_name(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, command: str
) -> None:  # (#239 m-6)
    card = tmp_path / "x\nOK ACTIVE other.json"
    card.write_text("{not json", encoding="utf-8")
    args = ["cards", command, str(card)]
    args += (["--signer", "iaudit-02", "--role", "IAUDIT", "--at", "2026-11-03T09:00:00Z"]
             if command == "sign" else ["--as-of", "2026-10-25T00:00:00Z"])  # fmt: skip
    cli.main(args)
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert "x\\nOK ACTIVE other.json" in out


def test_rl11_a_reason_is_escaped() -> None:  # (#239 m-2)
    assert "\n" not in str(Problem("f.toml", "k", "a\nREFUSE b"))
    assert "\n" not in str(Refusal(2, "c", "a\nREFUSE b"))


def test_rl12_escape_then_cut_and_format_characters() -> None:  # (#239 m-3, m-5)
    assert len(one_line("\x00" * 1000, 5)) == 8  # escaped first, so the cut bounds the output
    assert one_line("a\u202eb\u200bc\ufeffd", 50) == "a\\u202eb\\u200bc\\ufeffd"
    assert one_line("\u2066\u061c", 50) == "\\u2066\\u061c"  # an isolate, the Arabic mark (n-3)


def test_rl13_a_valid_card_under_a_forged_name_prints_one_ok_line(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:  # (#239 fix check n-2)
    card = tmp_path / "x\nOK ACTIVE other.json"
    card.write_text((EXAMPLES / "C-0001.json").read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["cards", "validate", str(card), "--as-of", "2026-10-25T00:00:00Z"]) == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert out.startswith("OK ")
    assert "x\\nOK ACTIVE other.json" in out


def test_rl14_many_bad_task_class_keys_make_one_bounded_message(tmp_path: Path) -> None:
    path = tmp_path / "tc.toml"
    path.write_text("[classes]\n" + "".join(f'"Bad {i}" = 1\n' for i in range(5000)), "utf-8")
    with pytest.raises(ValueError, match=r"tc\.toml: ") as error:  # (#239 fix check n-1)
        classes_load(path)
    assert len(str(error.value)) < 2300
