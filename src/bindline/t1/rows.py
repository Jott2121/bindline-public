"""T1's row reader (`docs/t1/adapter-design.md` T1-1 to T1-3): one repository's panel rows and
`t1_stats` row as a `scoring.Repo`, in each view. Part of T1's field adapter, since it maps the
panel's columns to the frontier's inputs, so the unsealing record hashes it with `adapter.py`.
Pure: it takes rows as mappings, a CSV reader's strings or a parquet table's values, and reads no
file. The dev dry run and the Mac runner both go through it, so they read the columns alike.

Views: `primary`; `a`, sensitivity (a), counts `reviewers_sensitivity` (in c_m, c_pre and the
fit, T1-6 item 3); `b`, sensitivity (b), drops `[bot]` authors from H_m, y1, y2 and the
pre-window cohort (T1-6 item 4). Agent PRs and p_a are the same in every view.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from bindline.t1 import adapter, scoring

Row = Mapping[str, Any]
VIEWS = {  # humans, merged, median, reviewers, pre created, pre merged, pre median
    "primary": ("opened_human", "merged", "median_ttm_h", "reviewers_primary",
                "pre_h_created", "pre_h_merged", "pre_ttm_median_h"),
    "a": ("opened_human", "merged", "median_ttm_h", "reviewers_sensitivity",
          "pre_h_created", "pre_h_merged", "pre_ttm_median_h"),
    "b": ("opened_human_nobot", "merged_nobot", "median_ttm_h_nobot", "reviewers_primary",
          "pre_h_created_nobot", "pre_h_merged_nobot", "pre_ttm_median_h_nobot"),
}  # fmt: skip


def _index(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def _number(value: Any) -> float | None:
    """A median cell: None when empty or null (a NaN stays NaN; scoring treats it as missing)."""
    return None if value is None or value == "" else float(value)


def repo(key: str, pre: Sequence[Row], post: Sequence[Row], stats: Row, view: str) -> scoring.Repo:
    """One repository: `pre` its six pre-window rows, `post` its rows for a_r to a_r+2."""
    humans, merged, median, reviewers, created, merged_pre, median_pre = VIEWS[view]
    pre = sorted(pre, key=lambda r: _index(r["month"]))
    first = _index(pre[0]["month"]) if pre else 0
    a_r = first + adapter.PRE_MONTHS
    if [_index(r["month"]) for r in pre] != list(range(first, a_r)):
        raise ValueError("a repository's pre-window is not six consecutive months")
    after = {_index(r["month"]): r for r in post}
    if len(post) != len(after) or sorted(after) != [a_r, a_r + 1, a_r + 2]:
        raise ValueError("a repository's post rows are not months a_r to a_r+2")
    used = [after[a_r + 1], after[a_r + 2]]  # month a_r is in neither window (T1 Windows)

    def month(r: Row) -> adapter.Month:
        return adapter.Month(adapter.hours_in(r["month"]), int(r[humans]), int(r["opened_agent"]),
                             int(r[reviewers]))  # fmt: skip

    return scoring.Repo(
        hid=key,
        pre=tuple(month(r) for r in pre),
        post=tuple(month(r) for r in used),
        y1=tuple(int(r[merged]) for r in used),
        y2=tuple(_number(r[median]) for r in used),
        pre_h_created=int(stats[created]),
        pre_h_merged=int(stats[merged_pre]),
        pre_ttm_median_h=_number(stats[median_pre]),
        pre_merged=sum(int(r[merged]) for r in pre),
    )


def _grouped(rows: Iterable[Row], key: str) -> dict[str, list[Row]]:
    out: dict[str, list[Row]] = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    return out


def repos(
    pre: Iterable[Row], post: Iterable[Row], stats: Iterable[Row], view: str, key: str = "repo_hid"
) -> list[scoring.Repo]:
    """Every repository of the three tables, sorted by key; the tables must name the same ones."""
    by_pre, by_post = _grouped(pre, key), _grouped(post, key)
    by_stats = {r[key]: r for r in stats}
    if not set(by_pre) == set(by_post) == set(by_stats):
        raise ValueError("the pre-window, post-window and statistics tables differ in repositories")
    return [repo(k, by_pre[k], by_post[k], by_stats[k], view) for k in sorted(by_stats)]


def p_a(stats: Iterable[Row]) -> float:
    """T1 Analysis: dev agent PRs created in the post-window, merged over opened, summed."""
    rows = list(stats)
    return scoring.p_a([int(r["post_a_created"]) for r in rows],
                       [int(r["post_a_merged"]) for r in rows])  # fmt: skip
