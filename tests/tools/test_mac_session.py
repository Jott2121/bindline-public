"""Tests for tools/data/mac_session.py (A-33), IDs W-01..W-03. Fake steps only: no data root."""

import sys
from pathlib import Path

import pytest
from tools.data import mac_session as ms


def step(label: str, code: str, **kw: object) -> ms.Step:
    return ms.Step(label, [sys.executable, "-c", code], **kw)  # type: ignore[arg-type]


def test_w01_one_line_per_step_and_the_first_failure_stops_the_part(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    after = tmp_path / "never"
    steps = [
        step("two lines", "print('a'); print('b')", show=slice(0, 2), save="kept.txt"),
        step("fails", "import sys; sys.exit('first\\nlast words')"),
        step("after", f"open({str(after)!r}, 'w')"),
    ]
    assert ms.run(steps, tmp_path) == 1
    assert capsys.readouterr().out.splitlines() == [
        "[1/3] ok two lines: a | b",
        "[2/3] FAILED fails (exit 1): last words",
    ]
    assert (tmp_path / "kept.txt").read_text() == "a\nb\n"
    assert not after.exists()
    assert not (tmp_path / "steps.txt").exists()


def test_w02_print_lists_commands_that_each_run_alone_from_the_clone(
    capsys: pytest.CaptureFixture[str],
) -> None:
    base = ["--data-root", "/d", "--work", "/w", "--print"]
    assert ms.main([*base, "part1", "--exclusions", "/m/names.csv"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 11
    assert all((ms.REPO / line.split()[1]).is_file() for line in lines)
    assert lines[6].endswith("exclusions /m/names.csv --out /w/part1/exclusions.csv")
    assert "--exclusions /w/part1/exclusions.csv" in lines[7]
    assert lines[-1].endswith("pull-manifest --out /w/part1/data-manifests/github-pull.json")
    assert (
        ms.main([*base, "part2", "--split-adr", "docs/adr/0017-split.md", "--salt", "a" * 40]) == 0
    )
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].endswith(f"draw --split-adr docs/adr/0017-split.md --salt {'a' * 40}")
    assert lines[2].endswith("write --dev --out /w/part2/export-dev")


def test_w03_refuses_a_work_directory_in_the_clone_or_a_part_run_twice(tmp_path: Path) -> None:
    assert ms.main(["--data-root", "/d", "--work", str(ms.REPO / "w"), "part1"]) == 2
    (tmp_path / "part2").mkdir()
    assert ms.main(["--data-root", "/d", "--work", str(tmp_path), "part2", "--split-adr", "x"]) == 2
