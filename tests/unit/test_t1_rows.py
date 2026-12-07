"""Tests for src/bindline/t1/rows.py (`docs/t1/adapter-design.md` T1-1 to T1-3), IDs TR-01..TR-05.

Synthetic rows only, as a CSV reader returns them (strings) or a parquet table does (numbers).
"""

from typing import Any

import pytest

from bindline.t1 import rows

PRE = ("2024-09", "2024-10", "2024-11", "2024-12", "2025-01", "2025-02")
POST = ("2025-03", "2025-04", "2025-05")


def month_row(key: str, month: str, i: int) -> dict[str, Any]:
    return {"repo_hid": key, "month": month, "opened_human": str(10 + i), "opened_agent": str(i),
            "merged": str(8 + i), "reviewers_primary": "2", "reviewers_sensitivity": "3",
            "n_reviews": "9", "opened_human_nobot": str(9 + i), "merged_nobot": str(7 + i),
            "median_ttm_h": f"{20 + i}.0000", "median_ttm_h_nobot": ""}  # fmt: skip


def stats_row(key: str) -> dict[str, Any]:
    return {"repo_hid": key, "pre_h_created": "60", "pre_h_merged": "48",
            "pre_h_created_nobot": "50", "pre_h_merged_nobot": "45", "carry_merged": "4",
            "carry_from_extra": "1", "post_a_created": "10", "post_a_merged": "4",
            "pre_ttm_median_h": "21.5000", "pre_ttm_median_h_nobot": "19.0000"}  # fmt: skip


def tables(keys: list[str]) -> tuple[list[dict[str, Any]], ...]:
    pre = [month_row(k, m, i) for k in keys for i, m in enumerate(PRE)]
    post = [month_row(k, m, 6 + i) for k in keys for i, m in enumerate(POST)]
    return pre, post, [stats_row(k) for k in keys]


def test_tr01_each_view_reads_its_columns_and_month_a_r_is_in_neither_window() -> None:
    pre, post, stats = tables(["b" * 64, "a" * 64])
    primary = rows.repos(pre, post, stats, "primary")
    assert [r.hid for r in primary] == ["a" * 64, "b" * 64]  # sorted
    r = primary[0]
    assert [m.humans for m in r.pre] == [10, 11, 12, 13, 14, 15]
    assert [m.humans for m in r.post] == [17, 18]  # a_r+1 and a_r+2; a_r (16) is left out
    assert r.y1 == (15, 16)
    assert r.y2 == (27.0, 28.0)
    assert {m.reviewers for m in (*r.pre, *r.post)} == {2}
    assert (r.pre_h_created, r.pre_h_merged, r.pre_ttm_median_h) == (60, 48, 21.5)
    assert r.pre_merged == sum(range(8, 14))
    assert r.post[0].hours == 720.0  # April 2025
    a = rows.repos(pre, post, stats, "a")[0]
    assert {m.reviewers for m in (*a.pre, *a.post)} == {3}
    b = rows.repos(pre, post, stats, "b")[0]
    assert [m.humans for m in b.post] == [16, 17]
    assert b.y1 == (14, 15)
    assert b.y2 == (None, None)  # empty cells
    assert (b.pre_h_created, b.pre_h_merged, b.pre_ttm_median_h) == (50, 45, 19.0)
    assert b.pre_merged == sum(range(7, 13))
    assert [m.agents for m in b.post] == [m.agents for m in r.post]  # agents are every view's
    assert {m.reviewers for m in (*b.pre, *b.post)} == {2}  # (b) moves [bot] PRs, not reviewers


def test_tr02_parquet_values_read_the_same() -> None:
    pre, post, stats = tables(["a" * 64])
    typed = [{k: (float(v) if "median" in k and v else (None if v == "" else v))
              for k, v in r.items()} for r in (*pre, *post)]  # fmt: skip
    for r in typed:
        for k in ("opened_human", "opened_agent", "merged", "reviewers_primary"):
            r[k] = int(str(r[k]))
    assert rows.repos(typed[:6], typed[6:], stats, "primary") == rows.repos(pre, post, stats,
                                                                            "primary")  # fmt: skip


@pytest.mark.parametrize(
    "how", ["gap", "post", "missing", "extra", "extra-post", "wrong-month", "duplicate-post"]
)
def test_tr03_a_broken_table_refuses(how: str) -> None:
    pre, post, stats = tables(["a" * 64, "b" * 64])
    if how == "gap":
        pre[2]["month"] = "2024-06"
    elif how == "post":
        post = [r for r in post if r["month"] != "2025-03"]
    elif how == "missing":
        stats = stats[:1]
    elif how == "extra":
        pre = [*pre, *tables(["c" * 64])[0]]
    elif how == "extra-post":
        post = [*post, *tables(["c" * 64])[1]]
    elif how == "wrong-month":
        post = [{**r, "month": "2025-06"} if r["month"] == "2025-05" else r for r in post]
    else:
        post = [*post, post[-1]]
    with pytest.raises(ValueError, match=r"six consecutive|a_r to a_r\+2|differ"):
        rows.repos(pre, post, stats, "primary")


def test_tr04_p_a_pools_the_dev_agent_cohort() -> None:
    stats = [stats_row("a" * 64), {**stats_row("b" * 64), "post_a_created": "30",
                                   "post_a_merged": "6"}]  # fmt: skip
    assert rows.p_a(stats) == pytest.approx(10 / 40)


def test_tr05_pre_rows_in_any_order_read_the_same() -> None:
    pre, post, stats = tables(["a" * 64])
    assert rows.repos(pre[::-1], post, stats, "primary") == rows.repos(pre, post, stats, "primary")
