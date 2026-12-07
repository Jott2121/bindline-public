"""T2's point statistics on one task family's error matrix (T2 lines 18-21, 28, 89, 96-99).

Part 1 of the analysis module: φ per pair, D_t, the zero-variance exclusion, the evaluability
rule for pairs, N_eff, and the two report-only sensitivities (rate-free correlation, parsing).
Part 2 is the item bootstrap (lines 90-95) and the verdict (Threshold, lines 25-30): one
`numpy.random.default_rng(20261022)` for the whole T2 analysis, drawing every resample of
`recon.faulted` and then every resample of `testgen.mutant` (COMMON §2; Jeff, Y A-75, 2026-11-12).

Input is one task family at a time: for each model, its outcome on each retained item, in the
same item order for every model ("correct", "wrong" or "unparseable"; line 85), and each model's
model family. e = 1 for wrong or unparseable, 0 for correct (line 18). Nothing here reads items,
answers or receipts, so it runs on synthetic matrices only until the scored run.

Read as:
- The rate-free sensitivity (line 98) "recomputes D_t", so it keeps line 89's exclusion: a model
  with a constant vector stays out, although the 0.5 cell correction would make its pairs
  computable. T2's RESULTS line states this reading.
- A sum of pair correlations whose exact means are equal can leave a floating-point residue
  near 1e-17. For line 98's report-only sign test, a D_t within TIE of zero is read as zero.
  The Threshold compares plainly: D_t > 0 and the interval's lower bound > 0 (Jeff, Y A-76,
  2026-11-12). Means are summed with math.fsum. T2's RESULTS line is to state both readings.
- A resample with one cross pair left is kept: line 93 discards only a mean with no pairs
  (Jeff, Y A-77, 2026-11-12).
- N_eff is infinite when the mean φ is -1/(k - 1), the least a k-model correlation matrix allows.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from typing import Any, Literal

import numpy as np

from tools.t2.items import FAMILIES

TASK_FAMILIES = FAMILIES  # recon.faulted, then testgen.mutant

Outcome = Literal["correct", "wrong", "unparseable"]
MIN_WITHIN, MIN_CROSS = 1, 2  # fewer pairs than this: not evaluable (Threshold, line 28)
TIE = 1e-12  # report-only: the rate-sensitive sign test and N_eff's zero denominator
UNPARSEABLE_FLAG = 10  # more unparseable answers than this on a task family is reported (line 99)
SEED = 20261022  # line 95 (PROPOSAL), COMMON §2's default
RESAMPLES = 10_000  # COMMON §2
DISCARD_LIMIT = Fraction(1, 10)  # more discarded than this share: not evaluable (lines 29, 93)
SCORED_N, UNDERPOWERED_BELOW = 200, 160  # Threshold, sample size


def errors(outcomes: Sequence[Outcome]) -> list[int]:
    """e per item: 1 if wrong or unparseable, 0 if correct (line 18)."""
    for outcome in outcomes:
        if outcome not in ("correct", "wrong", "unparseable"):
            raise ValueError(f"unknown outcome {outcome!r}")
    return [0 if o == "correct" else 1 for o in outcomes]


def table(a: Sequence[int], b: Sequence[int]) -> tuple[int, int, int, int]:
    """The pair's 2 x 2 error table: (both 1, a only, b only, both 0)."""
    if len(a) != len(b):
        raise ValueError("every pair uses the same retained items (line 20)")
    if not set(a) <= {0, 1} or not set(b) <= {0, 1}:  # also checked for every vector in d_t
        raise ValueError("an error vector holds only 0 and 1 (line 18)")
    n11 = sum(1 for x, y in zip(a, b, strict=True) if x and y)
    n10 = sum(1 for x, y in zip(a, b, strict=True) if x and not y)
    n01 = sum(1 for x, y in zip(a, b, strict=True) if y and not x)
    return n11, n10, n01, len(a) - n11 - n10 - n01


def constant(e: Sequence[int]) -> bool:
    """All 0 or all 1: no defined φ (line 89). An empty vector counts as constant."""
    return len(set(e)) < 2  # noqa: PLR2004 - two values


def phi(a: Sequence[int], b: Sequence[int]) -> float | None:
    """The Pearson correlation of two binary vectors (the phi coefficient), or None if either
    is constant."""
    n11, n10, n01, n00 = table(a, b)
    if constant(a) or constant(b):
        return None
    margins = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    return (n11 * n00 - n10 * n01) / math.sqrt(margins)


def rate_free(a: Sequence[int], b: Sequence[int]) -> float | None:
    """The tetrachoric approximation of line 98, or None if either vector is constant:
    r = (w - 1)/(w + 1), w = OR^k, OR from the 2 x 2 table with 0.5 added to every cell, and
    k = (1 - |p_m - p_n|/5 - (0.5 - p_min)^2)/2 with p_min the smallest marginal proportion."""
    if constant(a) or constant(b):
        return None
    n11, n10, n01, n00 = table(a, b)
    odds = ((n11 + 0.5) * (n00 + 0.5)) / ((n10 + 0.5) * (n01 + 0.5))
    p_m, p_n = (n11 + n10) / len(a), (n11 + n01) / len(a)
    p_min = min(p_m, 1 - p_m, p_n, 1 - p_n)
    k = (1 - abs(p_m - p_n) / 5 - (0.5 - p_min) ** 2) / 2
    w = math.pow(odds, k)
    return (w - 1) / (w + 1)


@dataclass(frozen=True)
class FamilyResult:
    """One task family's point statistics on one correlation (φ or the rate-free one)."""

    d_t: float | None  # None when not evaluable
    within: float | None
    cross: float | None
    pairs: dict[tuple[str, str], float]  # every pair of models with a defined correlation
    excluded: list[str]  # models with a constant error vector (line 89)
    error_counts: dict[str, int]
    evaluable: bool


def d_t(errs: Mapping[str, Sequence[int]], families: Mapping[str, str],
        measure: str = "phi") -> FamilyResult:  # fmt: skip
    """D_t = mean within-family correlation - mean cross-family correlation, each pair weighted
    equally (line 21), over the models whose error vectors are not constant (line 89)."""
    corr = {"phi": phi, "rate_free": rate_free}[measure]
    if set(errs) != set(families):
        raise ValueError("every model needs its model family")
    if any(not set(e) <= {0, 1} for e in errs.values()):
        raise ValueError("an error vector holds only 0 and 1 (line 18)")
    excluded = sorted(m for m, e in errs.items() if constant(e))
    kept = sorted(m for m in errs if m not in excluded)
    pairs: dict[tuple[str, str], float] = {}
    within: list[float] = []
    cross: list[float] = []
    for m, n in combinations(kept, 2):
        value = corr(errs[m], errs[n])
        if value is None:  # cannot happen for kept models; kept for safety
            continue
        pairs[m, n] = value
        (within if families[m] == families[n] else cross).append(value)
    evaluable = len(within) >= MIN_WITHIN and len(cross) >= MIN_CROSS
    w = math.fsum(within) / len(within) if within else None
    c = math.fsum(cross) / len(cross) if cross else None
    return FamilyResult(w - c if evaluable and w is not None and c is not None else None,
                        w, c, pairs, excluded, {m: sum(e) for m, e in errs.items()},
                        evaluable)  # fmt: skip


def n_eff(errs: Mapping[str, Sequence[int]], models: Sequence[str] | None = None) -> float | None:
    """N_eff = k / (1 + (k - 1)·mean φ) over the given models with a defined φ (line 96), None
    with fewer than two such models, and infinite at the least possible mean φ."""
    chosen = [m for m in (models if models is not None else sorted(errs)) if not constant(errs[m])]
    k = len(chosen)
    if k < 2:  # noqa: PLR2004 - a mean over pairs needs two models
        return None
    values = [phi(errs[m], errs[n]) for m, n in combinations(chosen, 2)]
    rho = math.fsum(v for v in values if v is not None) / len(values)
    denominator = 1 + (k - 1) * rho
    return math.inf if denominator <= TIE else k / denominator


@dataclass(frozen=True)
class Report:
    """One task family: the primary result and the report-only lines (lines 89, 94, 96-99)."""

    primary: FamilyResult
    rate_free: FamilyResult
    rate_sensitive: bool  # D_t on φ and on the rate-free scale differ in sign
    parsing: FamilyResult  # items any model left unparseable removed for all models
    parsing_removed: int
    unparseable: dict[str, int]
    many_unparseable: list[str]  # models with more than 10 unparseable answers
    n_eff: float | None
    n_eff_family: dict[str, float | None]  # per model family, e.g. the Claude tiers alone


def sign(x: float) -> int:
    """-1, 0 or 1, with a value within TIE of zero read as zero."""
    return 0 if abs(x) <= TIE else 1 if x > 0 else -1


def differ_in_sign(a: float | None, b: float | None) -> bool:
    """Line 98's "differ in sign" (zero is a sign of its own); a value that is not evaluable has
    no sign."""
    if a is None or b is None:
        return False
    return sign(a) != sign(b)


def report(outcomes: Mapping[str, Sequence[Outcome]], families: Mapping[str, str]) -> Report:
    """Every point statistic T2 reports for one task family."""
    lengths = {len(o) for o in outcomes.values()}
    if len(lengths) != 1:
        raise ValueError("every model needs an outcome on every retained item (line 20)")
    errs = {m: errors(o) for m, o in outcomes.items()}
    primary = d_t(errs, families)
    rate = d_t(errs, families, "rate_free")
    sensitive = differ_in_sign(primary.d_t, rate.d_t)
    bad = {i for o in outcomes.values() for i, x in enumerate(o) if x == "unparseable"}
    keep = [i for i in range(lengths.pop()) if i not in bad]
    parsing = d_t({m: [e[i] for i in keep] for m, e in errs.items()}, families)
    unparseable = {m: sum(1 for x in o if x == "unparseable") for m, o in outcomes.items()}
    groups = sorted(set(families.values()))
    return Report(primary, rate, sensitive, parsing, len(bad), unparseable,
                  sorted(m for m, n in unparseable.items() if n > UNPARSEABLE_FLAG),
                  n_eff(errs),
                  {g: n_eff(errs, [m for m in sorted(errs) if families[m] == g])
                   for g in groups})  # fmt: skip


def _resample_phis(e: np.ndarray, draws: np.ndarray) -> np.ndarray:
    """φ for every pair of rows of `e` on every resample (rows of `draws`); NaN where either
    resampled vector is constant. Shape (resamples, pairs), pairs in combinations order."""
    n = draws.shape[1]
    x = e[:, draws]  # (models, resamples, n)
    s = x.sum(axis=2).astype(float)
    out = []
    for m, k in combinations(range(e.shape[0]), 2):
        n11 = (x[m] & x[k]).sum(axis=1).astype(float)
        denominator = s[m] * (n - s[m]) * s[k] * (n - s[k])
        with np.errstate(invalid="ignore", divide="ignore"):
            out.append(np.where(denominator > 0, (n * n11 - s[m] * s[k]) / np.sqrt(denominator),
                                np.nan))  # fmt: skip
    return np.stack(out, axis=1)


def _mean(phis: np.ndarray, columns: np.ndarray) -> np.ndarray:
    """Each resample's mean over the chosen pairs that are defined there; NaN with none."""
    chosen = phis[:, columns]
    defined = ~np.isnan(chosen)
    count = defined.sum(axis=1)
    total = np.array([math.fsum(row[ok]) for row, ok in zip(chosen, defined, strict=True)])
    safe = np.where(count > 0, count, 1)
    return np.where(count > 0, total / safe, np.nan)  # summed as part 1 sums (fsum)


def within_discard_limit(discarded: int, resamples: int) -> bool:
    """At most 10% of the resamples discarded (line 93), compared exactly."""
    return discarded <= DISCARD_LIMIT * resamples


def threshold(point: float | None, lower: float | None) -> bool:
    """The Threshold's pass on one task family: D_t > 0 and the interval's lower bound > 0,
    compared plainly (Y A-76)."""
    return point is not None and lower is not None and point > 0 and lower > 0


def bootstrap(errs: Mapping[str, Sequence[int]], families: Mapping[str, str],
              rng: np.random.Generator, resamples: int = RESAMPLES) -> dict[str, Any]:  # fmt: skip
    """Lines 90-94 for one task family: draw `resamples` index vectors from `rng` in order, each
    `rng.integers(0, N_t, size=N_t)`, and recompute every φ and D_t on the same draw. Models
    excluded on the full items (line 89) stay out; a pair constant in a resample is left out of
    that resample's means; a resample with no within or no cross pair left is discarded (line
    93 as written: one cross pair is a mean; Y A-77)."""
    if resamples < 1:
        raise ValueError("a bootstrap needs at least one resample")
    point = d_t(errs, families)
    kept = [m for m in sorted(errs) if m not in point.excluded]
    n = len(next(iter(errs.values()))) if errs else 0
    draws = np.stack([rng.integers(0, n, size=n) for _ in range(resamples)]) if n else None
    e = np.array([errs[m] for m in kept], dtype=np.int8)
    values = np.full(resamples, np.nan)
    constant_share: dict[str, float] = dict.fromkeys(errs, 1.0)  # excluded: constant on every draw
    if draws is not None and kept:
        sums = e[:, draws].sum(axis=2)
        constant_share |= {m: float(np.mean((sums[i] == 0) | (sums[i] == n)))
                           for i, m in enumerate(kept)}  # fmt: skip
    if draws is not None and len(kept) >= 2:  # noqa: PLR2004 - a pair needs two models
        phis = _resample_phis(e, draws)
        within = np.array([families[m] == families[k] for m, k in combinations(kept, 2)])
        values = _mean(phis, within) - _mean(phis, ~within)  # NaN: a mean with no pairs
    usable = values[~np.isnan(values)]
    discarded = resamples - len(usable)
    lower, upper = (float(v) for v in np.percentile(usable, [2.5, 97.5], method="linear")) \
        if len(usable) else (None, None)  # fmt: skip
    evaluable = point.evaluable and within_discard_limit(discarded, resamples)
    passed = evaluable and threshold(point.d_t, lower)
    return {"d_t": point.d_t, "lower": lower if evaluable else None,
            "upper": upper if evaluable else None, "discarded": discarded,
            # (lower, upper) over the kept resamples even when void: never T2's interval
            "kept_only_interval": (lower, upper),
            "evaluable": evaluable, "passed": passed, "excluded": point.excluded,
            "error_counts": point.error_counts, "constant_share": constant_share,
            "items": n, "underpowered": n < UNDERPOWERED_BELOW}  # fmt: skip


def verdict(by_family: Mapping[str, Mapping[str, Sequence[int]]], families: Mapping[str, str],
            seed: int = SEED, resamples: int = RESAMPLES) -> dict[str, Any]:  # fmt: skip
    """T2's Threshold: pass only if D_t > 0 and the lower bound > 0 on both task families. One
    generator for the analysis draws every resample of each task family in TASK_FAMILIES order
    (COMMON §2; Y A-75). Not evaluable counts as a fail (K2)."""
    if tuple(by_family) != TASK_FAMILIES:
        raise ValueError(f"task families must be {TASK_FAMILIES}, in that order")
    rng = np.random.default_rng(seed)
    results = {t: bootstrap(by_family[t], families, rng, resamples) for t in TASK_FAMILIES}
    return {"seed": seed, "resamples": resamples, "families": results,
            "passed": all(r["passed"] for r in results.values()),
            "underpowered": any(r["underpowered"] for r in results.values())}  # fmt: skip
