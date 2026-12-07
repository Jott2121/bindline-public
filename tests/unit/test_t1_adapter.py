"""Tests for src/bindline/t1/adapter.py (`docs/t1/adapter-design.md` T1-2), IDs TA-01..TA-07.

Synthetic inputs only; float comparisons to 1e-12 relative where the design asks for equality.
"""

import math

import numpy as np
import pytest

from bindline.frontier import model
from bindline.t1 import adapter as ad

H = ad.hours_in("2025-03")  # 744 hours


def test_ta01_a_month_is_its_utc_days_times_24() -> None:
    assert (ad.hours_in("2024-02"), ad.hours_in("2025-02"), H) == (696.0, 672.0, 744.0)


def test_ta02_below_capacity_the_frontier_predicts_the_baselines_merged_count() -> None:
    for humans, agents, reviewers, s in ((40, 10, 3, 20.0), (5, 0, 1, 2.0), (0, 30, 8, 50.0)):
        month = ad.Month(H, humans, agents, reviewers)
        p = ad.pool(month, s, 0.7, 0.4)
        assert model.utilization(p) < 1
        y1, _ = ad.predict(month, s, 0.7, 0.4)
        assert y1 == pytest.approx(0.7 * humans + 0.4 * agents, rel=1e-12)


def test_ta03_at_or_past_capacity_y1_is_the_cap_and_y2_the_month() -> None:
    month = ad.Month(H, 300, 300, 2)  # 0.7·300 + 0.4·300 = 330 merges a month at s = 10 h
    y1, y2 = ad.predict(month, 10.0, 0.7, 0.4)
    assert model.utilization(ad.pool(month, 10.0, 0.7, 0.4)) >= 1
    assert y1 == pytest.approx(2 / 10.0 * H, rel=1e-12)
    assert y2 == H


def test_ta04_the_median_wait_is_the_frontiers_own_tail_at_one_half() -> None:
    busy = ad.pool(ad.Month(H, 120, 0, 2), 10.0, 1.0, 1.0)  # rho about 0.81
    wait = ad.median_wait(busy)
    assert model.delay_probability(busy) > ad.HALF
    assert model.tail(busy, wait) == pytest.approx(0.5, rel=1e-12)
    quiet = ad.pool(ad.Month(H, 10, 0, 3), 10.0, 1.0, 1.0)
    assert model.delay_probability(quiet) <= ad.HALF
    assert ad.median_wait(quiet) == 0.0
    empty = ad.Month(H, 0, 0, 0)
    assert ad.predict(empty, 7.0, 0.7, 0.4) == (0.0, 7.0)  # no arrivals: y2 is s
    assert ad.predict(ad.Month(H, 1, 0, 2), 800.0, 1.0, 1.0)[1] == H  # s alone passes h: capped
    middle = ad.pool(ad.Month(H, 60, 0, 2), 10.0, 1.0, 1.0)  # rho 0.40, C about 0.23
    assert 0.1 < model.delay_probability(middle) <= ad.HALF
    assert ad.median_wait(middle) == 0.0
    assert ad.predict(ad.Month(H, 60, 0, 2), 10.0, 1.0, 1.0)[1] == 10.0


def test_ta05_the_s_fit_hits_the_pre_window_median_and_rounds_c_half_up() -> None:
    pre = [ad.Month(ad.hours_in(m), 30, 2, r) for m, r in
           zip(("2024-09", "2024-10", "2024-11", "2024-12", "2025-01", "2025-02"),
               (2, 3, 2, 3, 2, 3), strict=True)]  # fmt: skip
    total = sum(m.hours for m in pre)
    lam_h, lam_a = 0.8 * 180 / total, 0.5 * 12 / total
    for target in (5.0, 30.0, 100.0):
        s = ad.fit_s(pre, target, 0.8, 0.5)
        assert s is not None
        p = model.Pool(c=3, s=s, cv=1.0, lam_h=lam_h, p_h=1.0, lam_a=lam_a, p_a=1.0)  # 2.5 -> 3
        assert ad.median_wait(p) + s == pytest.approx(target, rel=1e-6)
    assert ad.fit_s(pre, 5.0, 0.8, 0.5) < ad.fit_s(pre, 30.0, 0.8, 0.5)  # type: ignore[operator]
    low = [ad.Month(m.hours, 30, 2, r) for m, r in zip(pre, (2, 2, 3, 2, 2, 3), strict=True)]
    s = ad.fit_s(low, 100.0, 0.8, 0.5)  # mean 2.33 -> 2; 100 h needs queueing at c = 2 (Fable)
    assert s is not None
    p = model.Pool(c=2, s=s, cv=1.0, lam_h=lam_h, p_h=1.0, lam_a=lam_a, p_a=1.0)
    assert ad.median_wait(p) + s == pytest.approx(100.0, rel=1e-6)
    with pytest.raises(ValueError, match="not 6"):
        ad.fit_s(pre[:5], 30.0, 0.8, 0.5)


def test_ta06_no_arrivals_or_no_target_means_the_dev_fallback() -> None:
    pre = [ad.Month(744.0, 0, 0, 2)] * 6
    assert ad.fit_s(pre, 20.0, 0.8, 0.5) is None
    some = [ad.Month(744.0, 10, 0, 2)] * 6
    assert ad.fit_s(some, None, 0.8, 0.5) is None
    assert ad.fit_s(some, 0.0, 0.8, 0.5) is None
    assert ad.fit_s(some, float("nan"), 0.8, 0.5) is None  # a null median read back (Fable)
    assert ad.fit_s(some, np.float64("nan"), 0.8, 0.5) is None
    assert ad.fit_s(some, 20.0, 0.0, 0.5) is None  # p_h = 0 and no agent PRs
    assert ad.dev_fallback([3.0, None, 1.0, 2.0, 4.0]) == 2.0  # lower middle of 1, 2, 3, 4
    assert ad.dev_fallback([5.0, 1.0, None, 3.0]) == 3.0
    with pytest.raises(ValueError, match="no dev repository"):
        ad.dev_fallback([None, None])


def test_ta07_numpy_integers_from_the_panel_are_accepted() -> None:
    month = ad.Month(H, np.int64(20), np.int64(3), np.int64(2))  # type: ignore[arg-type]
    y1, y2 = ad.predict(month, 15.0, 0.6, 0.5)
    assert math.isfinite(y1)
    assert math.isfinite(y2)
    assert ad.pool(month, 15.0, 0.6, 0.5).c == 2
    assert ad.pool(month, 15.0, 0.6, 0.5).cv == 1.0  # item 5
