"""Tests for src/bindline/t1/scoring.py (`docs/t1/adapter-design.md` T1-3), IDs TC-01..TC-12.

Synthetic repositories only: never dev or holdout data.
"""

import math

import numpy as np
import pytest

from bindline.t1 import adapter as ad
from bindline.t1 import scoring as sc

H = ad.hours_in("2025-04")  # 720 hours
PRE = tuple(ad.Month(ad.hours_in(m), 20, 0, 2) for m in
            ("2024-10", "2024-11", "2024-12", "2025-01", "2025-02", "2025-03"))  # fmt: skip


def repo(hid: str, post: tuple[ad.Month, ...], y1: tuple[int, ...],
         y2: tuple[float | None, ...], target: float | None = 12.0) -> sc.Repo:  # fmt: skip
    return sc.Repo(hid, PRE, post, y1, y2, pre_h_created=100, pre_h_merged=80,
                   pre_ttm_median_h=target, pre_merged=96)  # fmt: skip


def test_tc01_the_baseline_shares() -> None:
    assert sc.p_h(repo("r", (), (), ())) == 0.8
    assert sc.p_h(sc.Repo("z", PRE, (), (), (), 0, 0, None, 0)) == 0.0  # 0/0 is 0 (T1-6)
    assert sc.p_a([10, 20, 0], [3, 6, 0]) == pytest.approx(0.3)


def test_tc02_errors_follow_t1s_metrics_and_the_y2_missing_rule() -> None:
    quiet = ad.Month(H, 25, 5, 2)  # below capacity: both models predict 0.8·25 + 0.5·5 = 22.5
    r = repo("r", (quiet, quiet), (20, 2), (30.0, 99.0))
    e = sc.errors(r, 0.5, 9.0)
    assert e.fitted
    assert e.frontier1 == pytest.approx(e.additive1, rel=1e-12)
    assert e.additive1 == pytest.approx((2.5 + 20.5) / 2)
    assert e.additive2 == pytest.approx(30.0 - 12.0)  # month 2 has 2 merges: y2 missing
    _, y2 = ad.predict(quiet, e.s, 0.8, 0.5)
    assert e.frontier2 == pytest.approx(abs(y2 - 30.0))
    k = 96 / 12  # pre-window merges per reviewer-month
    assert e.null1 == pytest.approx((abs(2 * k - 20) + abs(2 * k - 2)) / 2)
    assert (e.scale1, e.scale2) == (16.0, 12.0)
    none = sc.errors(repo("n", (quiet,), (1,), (5.0,), target=None), 0.5, 9.0)
    assert (none.frontier2, none.additive2, none.s, none.fitted) == (None, None, 9.0, False)
    nan = sc.errors(repo("m", (quiet,), (20,), (float("nan"),), target=float("nan")), 0.5, 9.0)
    assert (nan.frontier2, nan.additive2, nan.scale2, nan.fitted) == (None, None, None, False)


def test_tc03_one_sequence_of_draws_by_commons_rule() -> None:
    idx = sc.draws(7, resamples=5)
    rng = np.random.default_rng(sc.SEED)
    assert idx.tolist() == [rng.integers(0, 7, size=7).tolist() for _ in range(5)]
    assert sc.draws(7, resamples=5).tolist() == idx.tolist()


def test_tc04_paired_intervals_drop_missing_values_per_resample_only() -> None:
    idx = sc.draws(4, resamples=2000)
    values = [-1.0, -2.0, None, -3.0]
    out = sc._paired(values, idx)
    rng, means = np.random.default_rng(sc.SEED), []  # an independent plain-loop bootstrap
    for _ in range(2000):
        kept = [v for i in rng.integers(0, 4, size=4) if (v := values[i]) is not None]
        if kept:
            means.append(sum(kept) / len(kept))
    expected = np.percentile(means, [2.5, 97.5], method="linear")
    assert out["interval"] == pytest.approx(list(expected), abs=1e-12)
    assert out["resamples_used"] == len(means) < 2000
    assert out["delta"] == pytest.approx(-2.0)
    assert out["left_out"] == 1
    spread = [math.log(i + 1.37) * (-1) ** i + i * 0.013 for i in range(1, 12)]  # few ties
    got = sc._paired(spread, sc.draws(11))
    rng = np.random.default_rng(sc.SEED)
    loop = [sum(spread[i] for i in rng.integers(0, 11, size=11)) / 11 for _ in range(sc.RESAMPLES)]
    assert got["interval"] == pytest.approx(
        list(np.percentile(loop, [2.5, 97.5], method="linear")), abs=1e-12
    )
    assert got["interval"] != pytest.approx(
        list(np.percentile(loop, [2.5, 97.5], method="nearest")), abs=1e-12
    )  # the method matters here, so the test pins it
    assert sc._paired([None, None], sc.draws(2, resamples=10))["interval"] == [None, None]


def overloaded(i: int) -> sc.Repo:
    """Post months far past capacity, with outcomes at the frontier's cap: the frontier wins."""
    busy = ad.Month(H, 400 + i, 50, 2)
    s = sc.fitted_s(repo("x", (), (), ()), 0.5)
    assert s is not None
    cap = round(2 / s * H)
    return repo(f"r{i}", (busy, busy), (cap, cap + 1), (H - 1.0, H - 2.0))


def test_tc05_the_pass_rule_and_the_null_on_one_draw() -> None:
    repos = [overloaded(i) for i in range(12)]
    result = sc.score({"primary": (repos, 0.5, 9.0), "a": (repos, 0.5, 9.0)})
    primary = result["views"]["primary"]
    assert primary["y1"]["delta"] < 0
    assert primary["y2"]["delta"] < 0
    assert primary["y1"]["interval"][1] < 0
    assert result["passed"] is True
    assert result["views"]["a"]["y1"] == primary["y1"]  # same rows, same draws, same interval
    assert result["reviewer_only_null"]["delta"] is not None
    quiet = ad.Month(H, 25, 5, 2)
    same = [repo(f"q{i}", (quiet, quiet), (20 + i, 25), (30.0, 40.0)) for i in range(12)]
    tie = sc.score({"primary": (same, 0.5, 9.0)})
    assert tie["views"]["primary"]["y1"]["delta"] == pytest.approx(0.0, abs=1e-9)
    assert tie["passed"] is False  # a tie on y1 is a fail (T1 Threshold)


def test_tc06_fallback_repositories_are_counted() -> None:
    quiet = ad.Month(H, 25, 5, 2)
    rows = [repo("a", (quiet,), (20,), (30.0,)), repo("b", (quiet,), (20,), (30.0,), None)]
    out = sc.view(rows, 0.5, 9.0, sc.draws(2, resamples=50))
    assert out["fallback_repositories"] == 1
    assert out["y2"]["left_out"] == 1


def stat(delta: float | None, upper: float | None) -> dict[str, object]:
    return {"delta": delta, "interval": [None if upper is None else upper - 1, upper]}


def test_tc07_the_pass_rule_needs_both_metrics_and_both_bounds_below_zero() -> None:
    win = stat(-1.0, -0.1)
    assert sc.passes(win, win)
    assert not sc.passes(stat(-1.0, 0.0), win)  # an upper bound at 0 fails
    assert not sc.passes(stat(-1.0, 0.3), win)  # delta below 0, interval reaching above
    assert not sc.passes(win, stat(-1.0, 0.0))  # y1 passes, y2 fails
    assert not sc.passes(stat(0.0, -0.1), win)  # a tie fails
    assert not sc.passes(win, stat(None, None))  # no y2 anywhere
    assert sc.proxy_not_excluded(stat(-1.0, 0.0))  # the label at an upper bound of exactly 0
    assert not sc.proxy_not_excluded(stat(-1.0, -0.01))
    assert sc.proxy_not_excluded(stat(None, None))


def test_tc08_y2_counts_from_three_merges() -> None:
    quiet = ad.Month(H, 25, 5, 2)
    e = sc.errors(repo("r", (quiet, quiet), (3, 2), (30.0, 40.0)), 0.5, 9.0)
    assert e.additive2 == pytest.approx(30.0 - 12.0)  # month 1 (3 merges) only


def test_tc09_the_null_uses_each_months_reviewers_and_is_against_the_frontier() -> None:
    month = ad.Month(H, 25, 5, 5)  # 5 reviewers after adoption, 2 in each pre-window month
    r = repo("r", (month, month), (20, 25), (30.0, 40.0))
    e = sc.errors(r, 0.5, 9.0)
    k = 96 / 12
    assert e.null1 == pytest.approx((abs(5 * k - 20) + abs(5 * k - 25)) / 2)
    assert e.null1 is not None
    result = sc.score({"primary": ([r], 0.5, 9.0)})
    assert result["reviewer_only_null"]["delta"] == pytest.approx(e.frontier1 - e.null1)


def test_tc10_relative_deltas_divide_by_each_repositorys_scale() -> None:
    busy = ad.Month(H, 400, 50, 2)
    r = repo("r", (busy, busy), (60, 70), (300.0, 500.0), target=40.0)
    e = sc.errors(r, 0.5, 9.0)
    out = sc.view([r], 0.5, 9.0, sc.draws(1, resamples=20))
    assert e.frontier2 is not None
    assert e.additive2 is not None
    assert out["rel_y1"]["delta"] == pytest.approx((e.frontier1 - e.additive1) / 16.0)
    assert out["rel_y2"]["delta"] == pytest.approx((e.frontier2 - e.additive2) / 40.0)
    assert not math.isclose(out["rel_y1"]["delta"], out["y1"]["delta"])


def test_tc11_views_share_one_draw_over_every_repository_with_their_own_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    busy = ad.Month(H, 400, 50, 2)
    rows = [repo(f"r{i}", (busy, busy), (50 + i, 60), (200.0, 300.0), None) for i in range(5)]
    seen: list[int] = []
    real = sc.draws

    def recorded(n: int) -> np.ndarray:
        seen.append(n)
        return real(n, resamples=200)

    monkeypatch.setattr(sc, "draws", recorded)
    out = sc.score({"primary": (rows, 0.5, 9.0), "a": (rows, 0.5, 50.0)})
    assert seen == [5]  # one draw, over all five repositories
    assert out["views"]["primary"]["y1"]["delta"] != out["views"]["a"]["y1"]["delta"]
    with pytest.raises(ValueError, match="primary view's repositories"):
        sc.score({"primary": (rows, 0.5, 9.0), "a": (rows[::-1], 0.5, 9.0)})


def test_tc12_a_repository_without_pre_window_reviewers_is_left_out_of_the_null() -> None:
    lone = sc.Repo("z", tuple(ad.Month(m.hours, 20, 0, 0) for m in PRE), (ad.Month(H, 25, 5, 2),),
                   (20,), (30.0,), 100, 80, 12.0, 96)  # fmt: skip
    with_null = repo("r", (ad.Month(H, 25, 5, 2),), (20,), (30.0,))
    assert sc.errors(lone, 0.5, 9.0).null1 is None
    result = sc.score({"primary": ([lone, with_null], 0.5, 9.0)})
    assert result["reviewer_only_null"]["left_out"] == 1
