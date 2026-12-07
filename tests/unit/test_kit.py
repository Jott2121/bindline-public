"""The evidence-card kit (`docs/gate/kit-and-audit.md`, Part A): `bindline cards measure`. IDs
KT-01 and KT-04..KT-07; KT-02 and KT-03, on the worked plan, are in `test_kit_example.py`. All
data is synthetic; no T5 or T6 seed."""

import csv
import json
import shutil
from pathlib import Path

import pytest

from bindline.cards import measure
from bindline.cards.classes import Vocabulary
from bindline.cards.model import Estimate
from bindline.cli import main
from bindline.gate.registry import WILSON_TOLERANCE, wilson

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / "examples" / "kit"
AS_OF = "2026-12-01T00:00:00Z"
PILOTS = {"ap-invoice-match": "C-0101"}


def measure_args(pilot: Path, out: Path, *, classes: Path = KIT / "rules" / "task_classes.toml"
                 ) -> list[str]:  # fmt: skip
    return ["cards", "measure", str(pilot / "trials.csv"), "--protocol", str(pilot / "protocol.md"),
            "--header", str(pilot / "header.toml"), "--task-classes", str(classes),
            "--out", str(out)]  # fmt: skip


@pytest.mark.parametrize(("pilot", "card"), PILOTS.items())
def test_kt01_measure_rewrites_each_worked_example_byte_for_byte(
    tmp_path: Path, pilot: str, card: str
) -> None:
    out = tmp_path / f"{card}.json"
    assert main(measure_args(KIT / pilot, out)) == 0
    assert out.read_bytes() == (KIT / "cards" / f"{card}.json").read_bytes()


def test_kt04_every_share_rounds_to_a_valid_estimate_within_est_n() -> None:
    for n in (30, 31, 40, 97, 200):
        for k in range(n + 1):
            found = measure.estimate(k, n)
            Estimate(**found)  # the card model accepts it, a share of 0 or 1 included
            low, high = wilson(found["estimate"], n)
            assert abs(found["ci_low"] - low) <= WILSON_TOLERANCE
            assert abs(found["ci_high"] - high) <= WILSON_TOLERANCE
    assert measure.estimate(0, 40)["ci_low"] == 0.0
    assert measure.estimate(40, 40)["ci_high"] == 1.0


def test_kt04b_nearest_rank_quantiles() -> None:
    assert measure.nearest_rank([3.0, 1.0, 2.0, 4.0], 0.5) == 2.0
    assert measure.nearest_rank([3.0, 1.0, 2.0, 4.0], 0.9) == 4.0
    assert measure.nearest_rank([5.0], 0.5) == 5.0


def pilot_copy(tmp_path: Path) -> Path:
    pilot = tmp_path / "pilot"
    shutil.copytree(KIT / "ap-invoice-match", pilot)
    return pilot


def edit_row(pilot: Path, index: int, column: str, value: str) -> None:
    path = pilot / "trials.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[index][column] = value
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=measure.COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def keep_rows(pilot: Path, count: int) -> None:
    lines = (pilot / "trials.csv").read_text(encoding="utf-8").splitlines()
    (pilot / "trials.csv").write_text("\n".join(lines[: count + 1]) + "\n", encoding="utf-8")


def set_header(pilot: Path, old: str, new: str) -> None:
    path = pilot / "header.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def every_row(pilot: Path, column: str, value: str) -> None:
    for i in range(40):
        edit_row(pilot, i, column, value)


def reworked_not_accepted(pilot: Path) -> None:
    edit_row(pilot, 0, "accepted", "N")
    edit_row(pilot, 0, "reworked", "Y")


def unknown_version(pilot: Path) -> None:
    set_header(pilot, 'version = "invoice-agent@1.4.0@2026-10-01"', "version = ''")
    set_header(pilot, 'version_status = "known"', 'version_status = "unknown"')


def nothing_kept(pilot: Path) -> None:
    every_row(pilot, "accepted", "N")
    every_row(pilot, "reworked", "N")


def deep_header(pilot: Path) -> None:
    (pilot / "header.toml").write_text("x = " + "[" * 5000 + "]" * 5000 + "\n", encoding="utf-8")


NOTES = 'notes = "SYNTHETIC kit example: invented figures, not a measurement."'  # (#194 m-6)
REFUSALS = {
    "unquoted date": (
        lambda p: set_header(p, '"2027-04-30T00:00:00Z"', "2027-04-30T00:00:00Z"),
        "must be a quoted string",
    ),
    "unquoted date in a list": (
        lambda p: set_header(p, '"protocol_change"]', '"protocol_change", 2026-01-01]'),
        "must be a quoted string",
    ),
    "deep nesting": (deep_header, "not a readable UTF-8 TOML header"),
    "huge integer": (  # a ValueError in tomllib (#232 m-5), named in words (#235 m-4)
        lambda p: (p / "header.toml").write_text("x = " + "1" * 5000 + "\n", encoding="utf-8"),
        "header (an integer too large to read)",
    ),
    "not UTF-8": (  # the decode error keeps its own text (#236 m-1)
        lambda p: (p / "header.toml").write_bytes(b'x = "caf\xe9"\n'),
        "can't decode byte 0xe9",
    ),
    "huge hex integer": (  # loads, then cannot be printed (#235 m-1)
        lambda p: (p / "header.toml").write_text("x = 0x" + "f" * 5000 + "\n", encoding="utf-8"),
        "header (an integer too large to read)",
    ),
    "LAB key on FIELD": (
        lambda p: set_header(
            p, 'grade = "FIELD"', f'grade = "FIELD"\nharness_commit = "{"a" * 40}"'
        ),
        "does not belong on a FIELD card",
    ),
    "non-ASCII digit": (lambda p: edit_row(p, 0, "verify_minutes", "\u0665"), "verify_minutes"),
    "repeated item": (lambda p: edit_row(p, 1, "item_id", "INV-0001"), "is repeated"),
    "reworked not accepted": (
        reworked_not_accepted,
        "only an accepted item can be reworked",
    ),
    "too few rows": (lambda p: keep_rows(p, 29), "at least 30"),
    "sampled after measured": (
        lambda p: edit_row(p, 0, "sampled_at", "2026-11-03T00:00:00Z"),
        "after the header",
    ),
    "bad flag": (lambda p: edit_row(p, 0, "accepted", "yes"), "is not Y or N"),
    "bad minutes": (lambda p: edit_row(p, 0, "verify_minutes", "-1"), "verify_minutes"),
    "bad instant": (lambda p: edit_row(p, 0, "sampled_at", "2026-10-32T00:00:00Z"), "sampled_at"),
    "bad item id": (lambda p: edit_row(p, 0, "item_id", "Jane Doe"), "item_id"),
    "unknown version": (
        unknown_version,
        "PRIOR",
    ),
    "median zero": (lambda p: every_row(p, "verify_minutes", "0"), "median verify time is 0"),
    "nothing kept": (
        nothing_kept,
        "rework rate is 1",
    ),
    "unknown header key": (
        lambda p: set_header(p, 'grade = "FIELD"', 'grade = "FIELD"\nfoo = 1'),
        "foo is not a header key",
    ),
    "notes a date": (lambda p: set_header(p, NOTES, "notes = 2026-11-02"), "notes must be a"),
    "notes a list": (lambda p: set_header(p, NOTES, 'notes = ["a"]'), "notes must be a"),
    "PRIOR grade": (lambda p: set_header(p, 'grade = "FIELD"', 'grade = "PRIOR"'), "FIELD or LAB"),
    "horizon": (
        lambda p: set_header(p, '"2027-04-30T00:00:00Z"', '"2027-06-30T00:00:00Z"'),
        "V-07",
    ),
    "bad header": (
        lambda p: (p / "trials.csv").write_text("id,when\n", encoding="utf-8"),
        "the header must be exactly",
    ),
}


@pytest.mark.parametrize(("change", "says"), REFUSALS.values(), ids=list(REFUSALS))
def test_kt05_measure_refuses_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: object, says: str
) -> None:
    pilot = pilot_copy(tmp_path)
    change(pilot)  # type: ignore[operator]
    out = tmp_path / "card.json"
    assert main(measure_args(pilot, out)) == 2
    assert says in capsys.readouterr().out
    assert not out.exists()


def test_kt05b_a_refusal_names_the_real_line_after_blank_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pilot = pilot_copy(tmp_path)
    lines = (pilot / "trials.csv").read_text(encoding="utf-8").splitlines()
    lines[3] = lines[3].replace(",Y,N,", ",maybe,N,")  # the item on file line 4
    (pilot / "trials.csv").write_text("\n".join([lines[0], "", "", *lines[1:]]) + "\n", "utf-8")
    assert main(measure_args(pilot, tmp_path / "card.json")) == 2
    assert "trials line 6: accepted is not Y or N" in capsys.readouterr().out


def test_kt05c_a_refusal_names_the_first_line_of_a_record_that_spans_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pilot = pilot_copy(tmp_path)
    lines = (pilot / "trials.csv").read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].replace(",Y,N,", ',"Y\r\nN",N,')  # the first item, on lines 3 and 4
    lines[3] = lines[3].replace(",Y,N,", ',"Y\nN\nY",N,')  # the third item, on lines 6 to 8
    (pilot / "trials.csv").write_text("\n".join([lines[0], "", *lines[1:]]) + "\n", "utf-8")
    assert main(measure_args(pilot, tmp_path / "card.json")) == 2
    said = capsys.readouterr().out  # the record's first line, not its last (#194 m-7)
    assert "trials line 3: accepted is not Y or N" in said
    assert "trials line 6: accepted is not Y or N" in said


def test_kt06_measure_never_overwrites_and_needs_the_declaration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(tmp_path / "nowhere.json")  # a broken link is never written through
    assert main(measure_args(KIT / "ap-invoice-match", link)) == 2
    assert not (tmp_path / "nowhere.json").exists()
    out = tmp_path / "card.json"
    out.write_text("{}", encoding="utf-8")
    assert main(measure_args(KIT / "ap-invoice-match", out)) == 2
    assert out.read_text(encoding="utf-8") == "{}"
    empty = tmp_path / "task_classes.toml"
    empty.write_text("[work_streams]\n", encoding="utf-8")
    fresh = tmp_path / "fresh.json"
    assert main(measure_args(KIT / "ap-invoice-match", fresh, classes=empty)) == 2
    assert "V-03" in capsys.readouterr().out
    bad = tmp_path / "bad.toml"
    bad.write_text('[classes]\n"recon.faulted" = { sampling_protocol = true }\n', encoding="utf-8")
    assert main(measure_args(KIT / "ap-invoice-match", fresh, classes=bad)) == 2
    assert not fresh.exists()


def test_kt07_the_metrics_follow_the_log() -> None:
    pilot = KIT / "ap-invoice-match"
    with (pilot / "trials.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    card = json.loads((KIT / "cards" / "C-0101.json").read_text(encoding="utf-8"))
    kept = sum(r["accepted"] == "Y" for r in rows)
    not_kept = sum(r["accepted"] == "N" or r["reworked"] == "Y" for r in rows)
    assert card["metrics"]["success_at_80"]["estimate"] == round(kept / len(rows), 4)
    assert card["metrics"]["rework_rate"]["estimate"] == round(not_kept / len(rows), 4)
    assert card["provenance"]["receipt_hash"].startswith("sha256:")
    vocab = Vocabulary({"ap.invoice-match": True}, frozenset({"AP-OPS"}))
    assert measure.measure(pilot / "trials.csv", pilot / "protocol.md", pilot / "header.toml",
                           vocab) == (KIT / "cards" / "C-0101.json").read_text("utf-8")  # fmt: skip
