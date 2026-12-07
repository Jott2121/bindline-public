"""Tests for tools/hours_lint.py (plan §5.3, ADR-0006). IDs H-01..H-10; H-09, H-10 added later."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tools import hours_lint as hl

HEADER = "entry_id,date,week,who,mode,item,step,minutes,charged,pr,note"
GOOD = [
    "H-20261018-opus-01,2026-10-18,1,opus,bot-attended,M1,W1-08,10,Y,,PR-02 review",
    "H-20261018-jeff-01,2026-10-18,1,jeff,jeff-approval,M1,W1-08,2,Y,PR-02,merge Y A-02",
    "H-20261018-engineer-01,2026-10-18,1,engineer,unattended-agent,M1,W1-09b,20,N,PR-03,build",
]
BUDGET = ["week,start,end,item,minutes"] + [
    f"{w},{s},{e},{i},{m}"
    for w, s, e in [
        (1, "2026-10-18", "2026-10-24"),
        (2, "2026-10-25", "2026-10-31"),
        (3, "2026-11-01", "2026-11-07"),
        (4, "2026-11-08", "2026-11-14"),
    ]
    for i, m in (("M1", 30), ("M8", 10), ("S1", 5))
]

Run = Callable[..., tuple[int, str, str]]


def write(path: Path, lines: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{x}\n" for x in lines), encoding="utf-8")
    return path


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> Run:
    budget = write(tmp_path / "budget.csv", BUDGET)

    def _run(*args: str) -> tuple[int, str, str]:
        code = hl.main([*args, "--budget", str(budget)])
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def log(tmp_path: Path, rows: list[str], name: str = "PR-03.csv", folder: str = "wk01") -> Path:
    write(tmp_path / "hours" / folder / name, [HEADER, *rows])
    return tmp_path / "hours"


def test_h01_good_log_passes(run: Run, tmp_path: Path) -> None:
    code, out, err = run(str(log(tmp_path, GOOD)))
    assert (code, err) == (0, "")
    assert "3 rows" in out


def swap(field: int, value: str) -> Callable[[str], str]:
    def _swap(row: str) -> str:
        cells = row.split(",")
        cells[field] = value
        return ",".join(cells)

    return _swap


BAD_ROWS: dict[str, Callable[[str], str]] = {
    "entry-id-shape": swap(0, "H-2026-opus-1"),
    "entry-id-date": swap(0, "H-20261019-opus-01"),
    "entry-id-who": swap(0, "H-20261018-fable-01"),
    "date": swap(1, "2026-13-01"),
    "date-outside-week": swap(1, "2026-10-25"),
    "week-not-budgeted": swap(2, "9"),
    "who": swap(3, "bob"),
    "mode": swap(4, "attended"),
    "jeff-mode": swap(4, "jeff-approval"),
    "item": swap(5, "M14"),
    "item-dropped-should": swap(5, "S4"),
    "step": swap(6, "step-8"),
    "minutes-zero": swap(7, "0"),
    "minutes-high": swap(7, "601"),
    "minutes-text": swap(7, "ten"),
    "charged": swap(8, "N"),
    "pr": swap(9, "#2"),
    "note-long": swap(10, "x" * 81),
    "note-url": swap(10, "see https://example.invalid"),
    "columns": lambda row: row + ",extra",
}


@pytest.mark.parametrize("mutate", BAD_ROWS.values(), ids=list(BAD_ROWS))
def test_h02_each_bad_field_is_reported_with_its_line(
    run: Run, tmp_path: Path, mutate: Callable[[str], str]
) -> None:
    code, _, err = run(str(log(tmp_path, [GOOD[1], mutate(GOOD[0])])))
    assert code == 1
    assert "wk01/PR-03.csv:3:" in err


@pytest.mark.parametrize("item", ["S6", "S7"])
def test_h02a_the_added_shoulds_lint_clean(run: Run, tmp_path: Path, item: str) -> None:
    assert run(str(log(tmp_path, [swap(5, item)(GOOD[0])])))[0] == 0


def test_h02b_wrong_header_and_folder(run: Run, tmp_path: Path) -> None:
    root = tmp_path / "hours"
    write(root / "wk01" / "PR-04.csv", ["entry,date", *GOOD[:1]])
    write(root / "wk02" / "PR-05.csv", [HEADER, *GOOD[:1]])
    code, _, err = run(str(root))
    assert code == 1
    assert "wk01/PR-04.csv:1:" in err
    assert "wk02/PR-05.csv:2:" in err


def test_h03_entry_ids_unique_across_the_folder(run: Run, tmp_path: Path) -> None:
    root = log(tmp_path, GOOD[:1])
    log(tmp_path, GOOD[:1], name="lead-20261018.csv")
    code, _, err = run(str(root))
    assert code == 1
    assert "duplicate entry_id" in err


@pytest.mark.parametrize("name", ["notes.csv", "PR-3.csv", "lead-2026.csv"])
def test_h04_file_names_are_pr_or_lead_day(run: Run, tmp_path: Path, name: str) -> None:
    assert run(str(log(tmp_path, GOOD[:1], name=name)))[0] == 1


def test_h05_report_sums_columns_per_item(run: Run, tmp_path: Path) -> None:
    code, out, _ = run(str(log(tmp_path, GOOD)), "--report", "--week", "1")
    assert code == 0
    m1 = next(line.split() for line in out.splitlines() if line.startswith("M1 "))
    assert m1[1:] == ["2", "10", "12", "20", "30", "-18"]
    assert "Must through week 1: charged 12 of 40" in out
    assert "K6 (end of week 4): not due" in out


def test_h05a_item_c_lints_clean_and_stays_out_of_the_must_total(run: Run, tmp_path: Path) -> None:
    """Stage 16 logs as item C (ADR-0038): clean, and no Must minute or burn check moves."""
    code, out, err = run(
        str(log(tmp_path, [swap(5, "C")(row) for row in GOOD])), "--report", "--week", "1"
    )
    assert (code, err) == (0, "")
    assert "Must through week 1: charged 0 of 40" in out


def test_h06_burn_checks_fire_on_their_week(run: Run, tmp_path: Path) -> None:
    rows = [
        f"H-202611{d:02d}-opus-0{n},2026-11-{d:02d},4,opus,bot-attended,M1,W4-0{n},100,Y,,work"
        for n, d in ((1, 8), (2, 9))
    ]
    log(tmp_path, rows[:1], name="lead-20261108.csv", folder="wk04")
    root = log(tmp_path, rows[1:], name="lead-20261109.csv", folder="wk04")
    code, out, _ = run(str(root), "--report", "--week", "4")
    assert code == 0
    assert "Must through week 4: charged 200 of 160 (+25.0%)" in out
    assert "K6 (end of week 4): FIRES" in out


def test_h07_the_repository_log_passes() -> None:
    repo = Path(hl.__file__).resolve().parents[1]
    assert hl.main([str(repo / "docs" / "killlog" / "hours")]) == 0


def test_h08_bad_budget_exits_2(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    budget = write(tmp_path / "budget.csv", ["week,start,end,item,minutes", "1,2026-10-18,x,M1,30"])
    code = hl.main([str(log(tmp_path, GOOD)), "--budget", str(budget)])
    assert code == 2
    assert "budget" in capsys.readouterr().err


# H-09 (added with PR-07a1, not pre-registered): a split of a split PR is PR-<nn><letter><digit>.
@pytest.mark.parametrize(
    ("name", "code"), [("PR-07a1.csv", 0), ("PR-071.csv", 1), ("PR-07a12.csv", 1)]
)
def test_h09_second_level_split_names(run: Run, tmp_path: Path, name: str, code: int) -> None:
    row = "H-20261018-opus-01,2026-10-18,1,opus,bot-attended,M1,W1-08,10,Y,PR-07a1,split half"
    assert run(str(log(tmp_path, [row], name=name)))[0] == code


# H-10 (added with the daily hour file, Y A-62): every row of lead-YYYYMMDD.csv has that date.
def test_h10_a_day_file_holds_only_its_own_day(run: Run, tmp_path: Path) -> None:
    row = "H-20261019-opus-01,2026-10-19,1,opus,bot-attended,M1,W1-08,10,Y,,next day"
    root = log(tmp_path, [GOOD[0], row], name="lead-20261018.csv")
    code, _, err = run(str(root))
    assert code == 1
    assert "lead-20261018.csv:3: date must be 2026-10-18, the day file's date" in err
    assert "lead-20261018.csv:2:" not in err
