"""The M5 frontier under a periodic surge (`docs/frontier/design.md`, F-6).

External arrivals of both kinds are multiplied by `amplitude` for the first `duty * period` of
every period (T3, Periodic spike). Standard library only; no simulator.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from bindline.frontier import model
from bindline.frontier.model import TAIL, InputError, Pool, Region

GRID = 1000  # points per phase for the fluid case (F-6)


@dataclass(frozen=True)
class Spike:
    amplitude: float
    duty: float
    period: float

    def __post_init__(self) -> None:
        ok = all(model.finite(v) for v in (self.amplitude, self.duty, self.period))
        if not (ok and self.amplitude >= 1 and 0 < self.duty < 1 and self.period > 0):
            raise InputError("spike needs amplitude >= 1, 0 < duty < 1 and period > 0")

    @property
    def mean_factor(self) -> float:
        """Time-average arrival multiplier 1 + duty * (amplitude - 1)."""
        return 1 + self.duty * (self.amplitude - 1)

    @property
    def surge_weight(self) -> float:
        """The share of arrivals that come during the surge."""
        return self.amplitude * self.duty / self.mean_factor


def _scaled(pool: Pool, factor: float) -> Pool:
    return replace(pool, lam_h=pool.lam_h * factor, lam_a=pool.lam_a * factor)


def average_utilization(pool: Pool, spike: Spike) -> float:
    """F-2: rho_bar = rho * (1 + d * (A - 1))."""
    return model.utilization(pool) * spike.mean_factor


def spike_throughput(pool: Pool, spike: Spike) -> float:
    """F-3: accepted items per unit time over the cycle, at the time-average rates."""
    return model.throughput(_scaled(pool, spike.mean_factor))


def _p90(exceed: Callable[[float], float]) -> float:
    """The smallest t >= 0 with exceed(t) <= TAIL, by doubling then bisection."""
    if exceed(0.0) <= TAIL:
        return 0.0
    hi = 1.0
    while exceed(hi) > TAIL:
        hi *= 2
    lo = 0.0
    for _ in range(60):  # ample for float precision (Fable, PR-74)
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if exceed(mid) > TAIL else (lo, mid)
    return hi


def spike_p90(pool: Pool, spike: Spike) -> float:
    """F-6: the P90 wait to first review over the whole cycle; infinite if rho_bar >= 1."""
    if average_utilization(pool, spike) >= 1:
        return math.inf
    surge, w = _scaled(pool, spike.amplitude), spike.surge_weight
    if model.utilization(surge) < 1:  # peak below capacity: two stationary phases
        return _p90(lambda t: (1 - w) * model.tail(pool, t) + w * model.tail(surge, t))
    capacity = pool.c / pool.s
    reviews = model.utilization(pool) * capacity  # reviews per unit time at the base rate
    growth, drain = spike.amplitude * reviews - capacity, capacity - reviews
    surge_len, base_len = spike.duty * spike.period, (1 - spike.duty) * spike.period
    peak = growth * surge_len  # backlog in reviews at the end of the surge
    waits = [growth * surge_len * (i + 0.5) / GRID / capacity for i in range(GRID)]
    after = [max(0.0, peak - drain * base_len * (j + 0.5) / GRID) / capacity for j in range(GRID)]

    def exceed(t: float) -> float:
        surge_part = sum(model.tail(pool, t - f) for f in waits) / GRID
        base_part = sum(model.tail(pool, t - f) for f in after) / GRID
        return w * surge_part + (1 - w) * base_part

    return _p90(exceed)


def spike_region(pool: Pool, spike: Spike) -> Region:
    """F-4 with a spike: the falling region and distance at the time-average utilization."""
    rho_bar = average_utilization(pool, spike)
    return Region(rho_bar >= 1, abs(1 - rho_bar))
