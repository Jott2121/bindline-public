"""T3(0)'s closed forms (prereg T3, Data, T3(0) cases), written apart from the M5 frontier.

T3(0) checks the Ciw oracle against these and never uses the frontier (T3, Order of work, step
1), so nothing here imports `bindline.frontier`. Service rate mu, external arrival rate lam.
"""

import math


def erlang_c(c: int, a: float) -> float:
    """P(wait) in M/M/c with offered load a = lam/mu < c, from the explicit Erlang C sum."""
    if not 0 <= a < c:
        raise ValueError("needs 0 <= a < c")
    top = a**c / math.factorial(c) * c / (c - a)
    return top / (sum(a**k / math.factorial(k) for k in range(c)) + top)


def mmc_mean_wait(c: int, lam: float, mu: float = 1.0) -> float:
    """M/M/c mean wait in queue: C / (c*mu - lam)."""
    return erlang_c(c, lam / mu) / (c * mu - lam)


def mg1_mean_wait(lam: float, mean: float, cv: float) -> float:
    """M/G/1 mean wait (Pollaczek-Khinchine): rho * mean * (1 + cv^2) / (2 * (1 - rho))."""
    rho = lam * mean
    if not 0 <= rho < 1:
        raise ValueError("needs rho < 1")
    return rho * mean * (1 + cv**2) / (2 * (1 - rho))


def jackson_rework(c: int, lam: float, p: float, mu: float = 1.0) -> tuple[float, float]:
    """One M/M/c station whose finished items return with probability p (T3(0)): the mean
    number in the system is M/M/c's at lam_eff = lam / (1 - p), and the mean total time in the
    system is that number divided by lam. Returns (L, W)."""
    lam_eff = lam / (1 - p)
    rho = lam_eff / (c * mu)
    queue = erlang_c(c, lam_eff / mu) * rho / (1 - rho)
    number = queue + lam_eff / mu
    return number, number / lam
