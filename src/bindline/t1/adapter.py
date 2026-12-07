"""T1's field adapter (`docs/t1/adapter-design.md` T1-2; prereg T1 Analysis; Jeff, "defaults").

It maps one repository-month's observed inputs, and the repository's pre-window statistics, onto
the frozen M5 frontier's pool, and reads the frontier's two predictions back. It is a pure
function of its arguments: it imports only `bindline.frontier.model` and reads no file. The
unsealing record fixes this file by SHA-256 (T1 Analysis).

- Time is in hours; a month is its UTC days x 24 (item 1).
- c = max(1, the month's counted reviewers) (item 2).
- Arrivals are the PRs that will be merged, each reviewed once: lam_h = p_h·H/h and
  lam_a = p_a·A/h with the baseline's p_h and p_a, and both frontier acceptances 1 (item 3).
- s is fitted on the pre-window so that the frontier's median time to merge equals the
  repository's pooled pre-window median; with no fit, the dev fallback (item 4).
- cv = 1 (item 5).
- y1 = throughput x h; y2 = median wait + s, capped at h, and h at or past saturation (item 6).
  Below capacity the throughput is the arrival rate (F-3), so y1 is the baseline's own
  p_h·H + p_a·A, written once (`expected_merges`) so that a tie between the models is exact,
  not decided by rounding (Fable, deep dive area 3, finding 1).
"""

import calendar
import math
from collections.abc import Sequence
from dataclasses import dataclass

from bindline.frontier import model

TOL, STEPS = 1e-9, 200  # the s fit's relative tolerance and its step cap (T1-2 item 4)
HALF, PRE_MONTHS = 0.5, 6


@dataclass(frozen=True)
class Month:
    """One repository-month's observed inputs, the same ones the baseline gets."""

    hours: float  # h_m
    humans: int  # H_m: PRs opened not in A
    agents: int  # A_m: agent PRs opened
    reviewers: int  # R_m: reviewers_primary, or reviewers_sensitivity under sensitivity (a)


def hours_in(month: str) -> float:
    """h_m for a UTC month `YYYY-MM`."""
    return calendar.monthrange(int(month[:4]), int(month[5:7]))[1] * 24.0


def pool(month: Month, s: float, p_h: float, p_a: float) -> model.Pool:
    """The month's frontier pool (items 2, 3 and 5)."""
    return model.Pool(c=max(1, int(month.reviewers)), s=s, cv=1.0,
                      lam_h=p_h * month.humans / month.hours, p_h=1.0,
                      lam_a=p_a * month.agents / month.hours, p_a=1.0)  # fmt: skip


def median_wait(p: model.Pool) -> float:
    """The frontier's own median wait: P(wait > t) = C·exp(-theta·t) = 1/2 (F-5)."""
    if model.utilization(p) >= 1:
        return math.inf
    c = model.delay_probability(p)
    return math.log(2 * c) / model.decay(p) if c > HALF else 0.0


def expected_merges(month: Month, p_h: float, p_a: float) -> float:
    """p_h·H + p_a·A: the baseline's y1, and the frontier's throughput x h below capacity."""
    return p_h * month.humans + p_a * month.agents


def predict(month: Month, s: float, p_h: float, p_a: float) -> tuple[float, float]:
    """(y1, y2) predicted for the month (item 6)."""
    p = pool(month, s, p_h, p_a)
    if model.utilization(p) >= 1:
        return model.throughput(p) * month.hours, month.hours
    return expected_merges(month, p_h, p_a), min(median_wait(p) + s, month.hours)


def _pre_rates(pre: Sequence[Month], p_h: float, p_a: float) -> tuple[int, float, float]:
    """Item 4's pre-window pool: c_pre, and the six months' summed arrivals over summed hours.
    The pre-window is six months (T1 Windows); the panel has a row for each."""
    if len(pre) != PRE_MONTHS:
        raise ValueError(f"the pre-window has {len(pre)} months, not {PRE_MONTHS}")
    total = sum(m.hours for m in pre)
    c = max(1, math.floor(sum(m.reviewers for m in pre) / len(pre) + HALF))
    return c, sum(p_h * m.humans for m in pre) / total, sum(p_a * m.agents for m in pre) / total


def pre_pool(pre: Sequence[Month], s: float, p_h: float, p_a: float) -> model.Pool:
    """The pre-window pool at review time s: the fit's pool, and the dry run's rho_pre."""
    c, lam_h, lam_a = _pre_rates(pre, p_h, p_a)
    return model.Pool(c=c, s=s, cv=1.0, lam_h=lam_h, p_h=1.0, lam_a=lam_a, p_a=1.0)


def fit_s(pre: Sequence[Month], target: float | None, p_h: float, p_a: float) -> float | None:
    """Item 4: the s at which median wait + s equals `target` for the pre-window pool, or None
    when the pool has no arrivals or the target is missing, NaN or 0 (the dev fallback applies)."""
    c, lam_h, lam_a = _pre_rates(pre, p_h, p_a)
    if lam_h + lam_a <= 0 or target is None or math.isnan(target) or target <= 0:
        return None

    def time_to_merge(s: float) -> float:
        return median_wait(pre_pool(pre, s, p_h, p_a)) + s

    if time_to_merge(target) == target:  # no median wait at s = target: the root, exactly
        return target
    lo, hi = 0.0, c / (lam_h + lam_a)  # rises from 0 to infinity on (0, hi): one root
    for _ in range(STEPS):
        mid = (lo + hi) / 2
        if time_to_merge(mid) < target:
            lo = mid
        else:
            hi = mid
        if hi - lo <= TOL * hi:
            break
    return (lo + hi) / 2


def dev_fallback(fitted: Sequence[float | None]) -> float:
    """Item 4: the median of the dev repositories' fitted s, not fallen back; lower middle."""
    values = sorted(s for s in fitted if s is not None)
    if not values:
        raise ValueError("no dev repository has a fitted s")
    return values[(len(values) - 1) // 2]
