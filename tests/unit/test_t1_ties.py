"""Exact ties and the adapter's edges, IDs TT-01..TT-08 (Fable's deep dive, area 3).

Finding 1: below capacity the two models' y1 are one expression, and an s fit with no
pre-window wait returns its target exactly, so a tie is 0 and the strict pass rule fails it
(T1 Threshold) whatever the platform's rounding. The rest pin edges single-line mutants
survived: the reviewer floor, agent-only arrivals, targets under an hour, the mean over
repositories, the resample count and the refusals. Synthetic inputs only.
"""

import math

import numpy as np
import pytest

from bindline.frontier import model
from bindline.t1 import adapter as ad
from bindline.t1 import scoring as sc

H = ad.hours_in("2025-04")  # 720 hours
MONTHS = ("2024-10", "2024-11", "2024-12", "2025-01", "2025-02", "2025-03")
LIGHT = tuple(ad.Month(ad.hours_in(m), 20, 3, 2) for m in MONTHS)
P_A = 0.5605095541401274  # an awkward share, like the dev value


def test_tt01_below_capacity_y1_is_the_baselines_expression_exactly() -> None:
    for humans, agents, reviewers in ((40, 10, 3), (7, 3, 1), (0, 31, 8), (113, 0, 9)):
        month = ad.Month(H, humans, agents, reviewers)
        for p_h in (0.7, 0.8247422680412371, 1 / 3):
            assert model.utilization(ad.pool(month, 5.0, p_h, P_A)) < 1
            y1, _ = ad.predict(month, 5.0, p_h, P_A)
            assert y1 == p_h * humans + P_A * agents  # not approx: the tie must be exact
            frontier = model.throughput(ad.pool(month, 5.0, p_h, P_A)) * H
            assert y1 == pytest.approx(frontier, rel=1e-12)


def test_tt02_an_s_fit_with_no_pre_window_wait_returns_its_target_exactly() -> None:
    for target in (12.0, 0.5, 30.0, 0.0065):  # 0.5 and 0.0065 h: targets under an hour fit too
        assert ad.fit_s(LIGHT, target, 0.8, P_A) == target


def test_tt02b_with_a_pre_window_wait_the_fit_is_below_its_target() -> None:
    """Fable on #137: the shortcut fires only with no wait at s = target, never near one."""
    busy = tuple(ad.Month(m.hours, 300, 0, 2) for m in LIGHT)  # about 0.4 PRs an hour, c = 2
    s = ad.fit_s(busy, 4.0, 1.0, P_A)
    assert s is not None
    assert s < 4.0
    wait = ad.median_wait(ad.pre_pool(busy, s, 1.0, P_A))
    assert wait > 0
    assert s + wait == pytest.approx(4.0, rel=1e-8)
    lo, hi = 0.0, 4.0  # the s at which a wait first appears in this pool
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ad.median_wait(ad.pre_pool(busy, mid, 1.0, P_A)) == 0 else (lo, mid)
    target = hi * (1 + 1e-7)  # a wait of about 1e-7 relative at s = target: not a tie
    assert 0 < ad.median_wait(ad.pre_pool(busy, target, 1.0, P_A)) < 1e-3 * target
    near = ad.fit_s(busy, target, 1.0, P_A)
    assert near is not None
    assert near < target


def test_tt03_light_pools_tie_exactly_and_fail_the_strict_rule() -> None:
    repos = []
    for i in range(30):
        post = tuple(ad.Month(H, 15 + i % 7, i % 4, 2 + i % 3) for _ in range(2))
        repos.append(sc.Repo(f"h{i:02d}", LIGHT, post, (11 + i % 5, 9 + i % 3),
                             (4.0 + i, 7.5 + i / 3), pre_h_created=97 + i, pre_h_merged=80,
                             pre_ttm_median_h=3.0 + i / 7, pre_merged=96))  # fmt: skip
    result = sc.score(dict.fromkeys(("primary", "a", "b"), (repos, P_A, 9.4392)))
    primary = result["views"]["primary"]
    for metric in ("y1", "y2"):
        assert (primary[metric]["delta"], primary[metric]["interval"]) == (0.0, [0.0, 0.0])
    assert result["passed"] is False


def test_tt04_c_is_at_least_one_reviewer_and_counts_reviewers_above_it() -> None:
    month = ad.Month(H, int(1.5 * H), 0, 0)  # 1.5 PRs an hour at s = 1: rho 1.5 with c = 1
    assert ad.predict(month, 1.0, 1.0, 1.0) == ad.predict(ad.Month(H, int(1.5 * H), 0, 1),
                                                          1.0, 1.0, 1.0)  # fmt: skip
    assert ad.predict(month, 1.0, 1.0, 1.0)[1] == H  # saturated with one reviewer
    assert ad.predict(ad.Month(H, int(1.5 * H), 0, 2), 1.0, 1.0, 1.0)[1] < H


def test_tt05_agent_arrivals_alone_are_a_pre_window_pool() -> None:
    agents_only = tuple(ad.Month(m.hours, 0, 20, 2) for m in LIGHT)
    assert ad.fit_s(agents_only, 12.0, 0.0, P_A) == 12.0


def test_tt06_delta_mae_is_the_mean_over_repositories() -> None:
    idx = sc.draws(3)
    assert sc._paired([1.0, 2.0, 10.0], idx)["delta"] == pytest.approx(13 / 3, rel=1e-15)


def test_tt07_one_generator_and_ten_thousand_resamples() -> None:
    assert (sc.SEED, sc.RESAMPLES) == (20261022, 10_000)
    idx = sc.draws(5)
    assert idx.shape == (10_000, 5)
    assert np.array_equal(idx[0], np.random.default_rng(20261022).integers(0, 5, size=5))


def test_tt08_a_non_finite_difference_or_no_repository_is_an_error_not_a_verdict() -> None:
    with pytest.raises(ValueError, match="not finite"):
        sc._paired([math.inf, 1.0], sc.draws(2))
    with pytest.raises(ValueError, match="not finite"):
        sc._paired([math.nan, 1.0], sc.draws(2))
    with pytest.raises(ValueError, match="no repositories"):
        sc.score({v: ([], P_A, 9.4392) for v in ("primary", "a", "b")})
