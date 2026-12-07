"""T2's analysis body: everything the scored receipt records, from the error matrices.

`analyse` runs, for each task family in FAMILIES order, the point statistics and report-only
lines (`analysis.report`) and the exclusions (`matrix.FamilyMatrix`), then the bootstrap and the
Threshold (`analysis.verdict`, one generator for the analysis, Y A-75). The body is plain JSON:
an infinite N_eff is written "inf", tuple keys of pairs as "m|n" (a model name may not hold
"|"), numpy scalars become Python numbers, and a NaN is refused. Added by the scored harness,
not here: the provenance (the runner guard's tag, the commit, the uv.lock SHA-256, the item
and adjudicator hashes, the pinned list), the development runs' two-run agreement, and the
RESULTS line with the declared power sentence and limitations. Nothing here calls a model or
reads an item.
"""

import math
from collections.abc import Mapping
from typing import Any

import numpy as np

from tools.t2 import analysis
from tools.t2.items import FAMILIES
from tools.t2.matrix import FamilyMatrix, outcomes_by_family


def _json(value: Any) -> Any:
    """Plain JSON: inf as "inf", tuples as lists, pair keys joined with "|"."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        raise ValueError("a receipt never holds NaN")
    if isinstance(value, float) and math.isinf(value):
        return "inf" if value > 0 else "-inf"
    if isinstance(value, dict):
        return {("|".join(k) if isinstance(k, tuple) else k): _json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json(v) for v in value]
    return value


def _family_result(result: analysis.FamilyResult) -> dict[str, Any]:
    return {"d_t": result.d_t, "within": result.within, "cross": result.cross,
            "pairs": result.pairs, "excluded": result.excluded,
            "error_counts": result.error_counts, "evaluable": result.evaluable}  # fmt: skip


def analyse(
    matrices: Mapping[str, FamilyMatrix],
    families: Mapping[str, str],
    seed: int = analysis.SEED,
    resamples: int = analysis.RESAMPLES,
) -> dict[str, Any]:
    """The receipt body for one scored run of T2."""
    if tuple(matrices) != FAMILIES:
        raise ValueError(f"task families must be {FAMILIES}, in that order")
    if any("|" in m for m in families):
        raise ValueError("a model name may not hold '|', the pair-key separator")
    by_family = outcomes_by_family(matrices)
    errors = {t: {m: analysis.errors(o) for m, o in by_family[t].items()} for t in FAMILIES}
    decided = analysis.verdict(errors, families, seed, resamples)
    body: dict[str, Any] = {
        "test": "T2", "seed": seed, "resamples": resamples, "model_families": dict(families),
        "passed": decided["passed"], "underpowered": decided["underpowered"],
        "task_families": {},
    }  # fmt: skip
    for t in FAMILIES:
        m, report = matrices[t], analysis.report(by_family[t], families)
        body["task_families"][t] = {
            "items_retained": len(m.items), "items": m.items, "removed": m.removed,
            "timeouts": m.timeouts, "unparseable": m.unparseable,
            "primary": _family_result(report.primary),
            "bootstrap": decided["families"][t],
            "rate_free": _family_result(report.rate_free),
            "rate_sensitive": report.rate_sensitive,
            "parsing": _family_result(report.parsing),
            "parsing_removed": report.parsing_removed,
            "many_unparseable": report.many_unparseable,
            "n_eff": report.n_eff, "n_eff_family": report.n_eff_family,
        }  # fmt: skip
    return _json(body)  # type: ignore[no-any-return]
