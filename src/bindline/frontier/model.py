"""The M5 frontier's steady-state arithmetic (`docs/frontier/design.md`, F-1 to F-5).

Erlang C with the Allen-Cunneen factor, an acceptance and rework term and two kinds of work (P3
M5; IDE2 §3.2 item 2; IDE §3.3). Standard library only, floats, no import from the gate, no data,
no simulator, no fitted parameter and no T5 computation (CONTRIBUTING, Seal rule).
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass

TAIL = 0.1  # the P90 rule's exceedance: P(wait > P90) = 0.1


class InputError(ValueError):
    """An input outside F-1's ranges."""


@dataclass(frozen=True)
class Pool:
    """F-1: `c` reviewers, mean review time `s` and its coefficient of variation `cv`, and two
    kinds of work with external arrival rates `lam_h`, `lam_a` and acceptance probabilities
    `p_h`, `p_a` per review. A rejected item rejoins the queue for rework."""

    c: int
    s: float
    cv: float
    lam_h: float
    p_h: float
    lam_a: float = 0.0
    p_a: float = 1.0

    def __post_init__(self) -> None:
        whole = type(self.c) is int and self.c >= 1  # a bool is refused
        rates = (self.s, self.cv, self.lam_h, self.lam_a)
        rates_ok = all(finite(x) for x in rates) and self.s > 0 and min(rates[1:]) >= 0
        probs_ok = all(finite(x) and 0 < x <= 1 for x in (self.p_h, self.p_a))
        if not (whole and rates_ok and probs_ok):
            raise InputError(f"out of range: {self}")


def finite(x: object) -> bool:
    """A finite number that is not a bool."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def reviews(pool: Pool) -> float:
    """F-2: reviews per unit time; each item is reviewed 1/p times on average."""
    return pool.lam_h / pool.p_h + pool.lam_a / pool.p_a


def load(pool: Pool) -> float:
    """F-2: offered load a = reviews * s."""
    return reviews(pool) * pool.s


def utilization(pool: Pool) -> float:
    """F-2: rho = a / c."""
    return load(pool) / pool.c


def served_share(pool: Pool) -> float:
    """F-3: at or past saturation, the share theta in (0, 1] of queue entries served under
    first-in, first-out with rework, solving f_h + f_a = c/s (Fable, PR-73 B2); 1 below it."""
    if utilization(pool) < 1:
        return 1.0
    capacity, lo, hi = pool.c / pool.s, 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(_review_rates(pool, mid)) < capacity else (lo, mid)
    return hi


def _review_rates(pool: Pool, theta: float) -> tuple[float, float]:
    """Each kind's review rate f_k = theta * lam_k / (1 - theta * (1 - p_k))."""
    return (
        theta * pool.lam_h / (1 - theta * (1 - pool.p_h)),
        theta * pool.lam_a / (1 - theta * (1 - pool.p_a)),
    )


def throughput(pool: Pool) -> float:
    """F-3: accepted items per unit time. All arrivals below saturation; at or past it the
    reviewers work at c/s and throughput is p_h * f_h + p_a * f_a, which is IDE §3.3's
    (c/s) * P(accept | reviewed) with the reviewed mix. The two meet at rho = 1."""
    if utilization(pool) < 1:
        return pool.lam_h + pool.lam_a
    f_h, f_a = _review_rates(pool, served_share(pool))
    return pool.p_h * f_h + pool.p_a * f_a


def erlang_c(c: int, a: float) -> float:
    """The Erlang C delay probability for c servers and offered load a < c, from the Erlang B
    recursion B(k) = a·B(k-1) / (k + a·B(k-1)), which is stable for large c."""
    if not 0 <= a < c:
        raise InputError("Erlang C needs 0 <= a < c")
    b = 1.0
    for k in range(1, c + 1):
        b = a * b / (k + a * b)
    return c * b / (c - a * (1 - b))


def decay(pool: Pool) -> float:
    """F-5 step 3: the tail's decay rate theta = (c - a) / (s·k), with the Allen-Cunneen factor
    k = (ca² + cv²) / 2 and ca² = 1 (Poisson external arrivals), so k is at least 1/2."""
    k = (1 + pool.cv**2) / 2
    return (pool.c - load(pool)) / (pool.s * k)


def delay_probability(pool: Pool) -> float:
    """F-5 step 1: C = C(c, a), the probability that an item waits; 1 at or past saturation."""
    return erlang_c(pool.c, load(pool)) if utilization(pool) < 1 else 1.0


def mean_wait(pool: Pool) -> float:
    """F-5 step 3: the mean wait to first review, C / theta; infinite at or past saturation."""
    if utilization(pool) >= 1:
        return math.inf
    return delay_probability(pool) / decay(pool)


def tail(pool: Pool, t: float) -> float:
    """F-5: P(wait > t) ~ C·exp(-theta·t) for t >= 0, below saturation; 1 at or past it."""
    if t < 0 or utilization(pool) >= 1:
        return 1.0
    return delay_probability(pool) * math.exp(-decay(pool) * t)


def p90_wait(pool: Pool) -> float:
    """F-5 step 4: ln(C / 0.1) / theta when C > 0.1, else 0; infinite at or past saturation."""
    if utilization(pool) >= 1:
        return math.inf
    c = delay_probability(pool)
    return math.log(c / TAIL) / decay(pool) if c > TAIL else 0.0


@dataclass(frozen=True)
class Region:
    """F-4: whether the pool is in the falling region (rho >= 1) and its distance from the
    boundary in utilization, never negative."""

    falling: bool
    distance: float


def region(pool: Pool) -> Region:
    rho = utilization(pool)
    return Region(rho >= 1, abs(1 - rho))


SERVICE_CLASSES = {1.0: "exponential", 2.0: "lognormal"}  # cv -> T3 service class
VALIDATED_ACCEPTANCE, MAX_C = 0.9, 34


def validated(pool: Pool, limits: Mapping[str, float] | None) -> bool:
    """F-4: inside the region T3 validated. `limits` maps a service class to its u_v, from
    the T3(1) grid (stage 6), supplied by the caller; with none, every pool is outside."""
    service = next((v for k, v in SERVICE_CLASSES.items() if math.isclose(pool.cv, k)), "")
    kinds = [p for lam, p in ((pool.lam_h, pool.p_h), (pool.lam_a, pool.p_a)) if lam > 0]
    if not limits or service not in limits or not 1 <= pool.c <= MAX_C:
        return False
    at_09 = all(math.isclose(p, VALIDATED_ACCEPTANCE) for p in kinds)
    return at_09 and utilization(pool) <= limits[service]
