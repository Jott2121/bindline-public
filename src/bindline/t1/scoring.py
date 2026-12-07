"""T1's scoring module (`docs/t1/adapter-design.md` T1-3; prereg T1 Primary metrics, Threshold and
Analysis): the additive baseline, the per-repository errors of both models, ΔMAE, the paired
cluster bootstrap and the report-only comparisons. A pure function of per-repository tables: it
reads no file. The unsealing record fixes this file by SHA-256 (T1 Analysis).

A view is one set of input columns: the primary columns, sensitivity (a)'s reviewer count or
sensitivity (b)'s `_nobot` columns; the caller builds each view's `Repo` rows, and the dev
fallback s of each view is named in the unsealing record. All intervals use one sequence of
bootstrap draws (T1-3), drawn once by `draws`.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Any

import numpy as np

from bindline.t1 import adapter

SEED, RESAMPLES, MIN_MERGES = 20261022, 10_000, 3  # T1 Analysis; y2 is missing below 3 merges


@dataclass(frozen=True)
class Repo:
    """One holdout (or dev) repository's inputs and outcomes in one view."""

    hid: str
    pre: tuple[adapter.Month, ...]  # months a_r-6 to a_r-1
    post: tuple[adapter.Month, ...]  # months a_r+1 and a_r+2
    y1: tuple[int, ...]  # PRs merged in each post month
    y2: tuple[float | None, ...]  # each post month's median time to merge, hours
    pre_h_created: int
    pre_h_merged: int
    pre_ttm_median_h: float | None  # the additive baseline's ŷ2
    pre_merged: int  # Σ of the panel's six pre-window `merged`


@dataclass(frozen=True)
class Errors:
    """One repository's mean absolute errors, and its scales; None where it has no value."""

    frontier1: float
    additive1: float
    frontier2: float | None
    additive2: float | None
    null1: float | None  # the reviewer-only null's y1 error; None when its reviewer sum is 0
    scale1: float  # the pre-window mean monthly merges
    scale2: float | None  # the pre-window median time to merge
    s: float
    fitted: bool


def _present(x: float | None) -> float | None:
    """None for a missing value, whether it arrives as None or as a NaN read from a table."""
    return None if x is None or math.isnan(x) else x


def p_h(repo: Repo) -> float:
    """Share of pre-window PRs not in A merged by the pull; 0 when none was created (T1-6)."""
    return repo.pre_h_merged / repo.pre_h_created if repo.pre_h_created else 0.0


def p_a(created: Sequence[int], merged: Sequence[int]) -> float:
    """Dev agent PRs created in the post-window, merged over opened, summed (T1 Analysis)."""
    return sum(merged) / sum(created)


def fitted_s(repo: Repo, pa: float) -> float | None:
    return adapter.fit_s(repo.pre, repo.pre_ttm_median_h, p_h(repo), pa)


def errors(repo: Repo, pa: float, fallback: float) -> Errors:
    """Both models' MAE over the repository's post-window months (T1 Primary metrics)."""
    ph, fit, target = p_h(repo), fitted_s(repo, pa), _present(repo.pre_ttm_median_h)
    s = fallback if fit is None else fit
    f1, a1, f2, a2 = [], [], [], []
    for month, y1, raw2 in zip(repo.post, repo.y1, repo.y2, strict=True):
        frontier = adapter.predict(month, s, ph, pa)
        f1.append(abs(frontier[0] - y1))
        a1.append(abs(adapter.expected_merges(month, ph, pa) - y1))
        y2 = _present(raw2)
        if y1 >= MIN_MERGES and y2 is not None and target is not None:
            f2.append(abs(frontier[1] - y2))
            a2.append(abs(target - y2))
    reviewer_months = sum(m.reviewers for m in repo.pre)
    null = None
    if reviewer_months:
        k = repo.pre_merged / reviewer_months
        null = fmean(abs(k * m.reviewers - y) for m, y in zip(repo.post, repo.y1, strict=True))
    return Errors(fmean(f1), fmean(a1), fmean(f2) if f2 else None, fmean(a2) if a2 else None,
                  null, repo.pre_merged / len(repo.pre), target, s,
                  fit is not None)  # fmt: skip


def draws(n: int, seed: int = SEED, resamples: int = RESAMPLES) -> np.ndarray:
    """COMMON §2: one generator, each resample's n indices drawn in order, reused for every
    interval."""
    rng = np.random.default_rng(seed)
    return np.stack([rng.integers(0, n, size=n) for _ in range(resamples)])


def _paired(diffs: Sequence[float | None], idx: np.ndarray) -> dict[str, Any]:
    """The equal-weight mean of per-repository differences and its percentile 95% interval;
    repositories without a value are dropped from each resample's mean only."""
    if any(d is not None and not math.isfinite(d) for d in diffs):
        raise ValueError("a per-repository difference is not finite")
    values = np.array([np.nan if d is None else d for d in diffs], dtype=float)
    left_out = int(np.isnan(values).sum())
    if left_out == len(values):
        return {"delta": None, "interval": [None, None], "left_out": left_out,
                "resamples_used": 0}  # fmt: skip
    sample = values[idx]  # one row per resample
    sample = sample[np.isfinite(sample).any(axis=1)]  # a resample with no value is not used
    low, high = np.percentile(np.nanmean(sample, axis=1), [2.5, 97.5], method="linear")
    return {"delta": float(np.nanmean(values)), "interval": [float(low), float(high)],
            "left_out": left_out, "resamples_used": len(sample)}  # fmt: skip


def passes(y1: dict[str, Any], y2: dict[str, Any]) -> bool:
    """T1 Threshold: ΔMAE < 0 on both metrics and both intervals' upper bounds below 0."""
    return all(m["delta"] is not None and m["delta"] < 0 and m["interval"][1] is not None
               and m["interval"][1] < 0 for m in (y1, y2))  # fmt: skip


def proxy_not_excluded(null: dict[str, Any]) -> bool:
    """T1 Analysis: the label when the null's upper bound is not below 0."""
    return null["interval"][1] is None or null["interval"][1] >= 0


def view(repos: Sequence[Repo], pa: float, fallback: float, idx: np.ndarray) -> dict[str, Any]:
    """ΔMAE for y1 and y2 with their intervals, and ΔMAE_rel, for one view."""
    errs = [errors(r, pa, fallback) for r in repos]
    d2 = [None if e.frontier2 is None or e.additive2 is None else e.frontier2 - e.additive2
          for e in errs]  # fmt: skip
    rel1 = [(e.frontier1 - e.additive1) / e.scale1 if e.scale1 else None for e in errs]
    rel2 = [None if d is None or not e.scale2 else d / e.scale2
            for d, e in zip(d2, errs, strict=True)]  # fmt: skip
    return {
        "y1": _paired([e.frontier1 - e.additive1 for e in errs], idx),
        "y2": _paired(d2, idx),
        "rel_y1": _paired(rel1, idx),
        "rel_y2": _paired(rel2, idx),
        "fallback_repositories": sum(not e.fitted for e in errs),
        "errors": {r.hid: e for r, e in zip(repos, errs, strict=True)},
    }


def score(views: dict[str, tuple[Sequence[Repo], float, float]]) -> dict[str, Any]:
    """T1's result: every view under one sequence of draws, the pass rule on the primary view,
    the reviewer-only null and its label (T1 Threshold and Analysis)."""
    repos = views["primary"][0]
    if not repos:
        raise ValueError("no repositories to score")
    hids = [r.hid for r in repos]
    if any([r.hid for r in rows] != hids for rows, _, _ in views.values()):
        raise ValueError("every view must hold the primary view's repositories in its order")
    idx = draws(len(repos))
    out = {name: view(r, a, s, idx) for name, (r, a, s) in views.items()}
    primary = out["primary"]
    errs = [primary["errors"][r.hid] for r in repos]
    null = _paired([None if e.null1 is None else e.frontier1 - e.null1 for e in errs], idx)
    return {"passed": passes(primary["y1"], primary["y2"]), "views": out,
            "reviewer_only_null": null,
            "capacity_proxy_not_excluded": proxy_not_excluded(null)}  # fmt: skip
