"""T1's dev dry run (`docs/t1/adapter-design.md` T1-5 step 3): development numbers, never T1.

Reads the five files Jeff commits to `data-manifests/t1/dev/` (43 dev repositories by `repo_hid`;
`MANIFEST.sha256` checked first) and reports, for each view (rows.VIEWS):
- p_a, pooled over the dev repositories (T1 Analysis), and the dev fallback s (T1-2 item 4),
  which the unsealing record fixes;
- how many repositories fitted an s, and the distribution of their fitted pre-window
  utilization rho_pre, with the count at 0.9 or above;
- how many dev post-window months the frontier puts at or past capacity;
- the in-sample dev comparison (ΔMAE for y1 and y2 with intervals): development only, since
  p_a and the fallback come from these same rows. T1 is scored on the holdout alone.

If most repositories fit near rho_pre = 1, the frontier acts in T1 as a saturation flag more than
a queue model, and Jeff sees that before the unsealing Y (T1-5 step 3). Only aggregates are
printed or written; no per-repository row. `--record PATH` also writes the unsealing record's
data file (`run.RECORD`): the code hashes from this working tree, p_a, each view's fallback s and
the T1-6 choices; the unsealing ADR quotes its SHA-256. Exit 0, or 2 when a file or its
manifest does not check.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

if not __package__:  # run as `python tools/t1/dev.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bindline.frontier import model
from bindline.t1 import adapter, rows, scoring
from tools.t1 import run

REPO = Path(__file__).resolve().parents[2]
DEV = REPO / "data-manifests" / "t1" / "dev"
CSVS = ("panel_pre_dev.csv", "panel_dev_post.csv", "t1_stats_dev.csv")
NEAR = 0.9  # rho_pre at or above this is reported as near capacity
CHOICES = (  # docs/t1/adapter-design.md T1-6: the record states each as a choice
    "p_h = 0 when a repository created no non-agent pre-window PR",
    "sensitivity (a) counts reviewers_sensitivity in c_m, c_pre and the s fit",
    "sensitivity (b) reads 'the y2 pool' as the post-window medians and the pre-window pool",
    "one sequence of bootstrap draws for every interval",
    "T1's field adapter is src/bindline/t1/adapter.py with src/bindline/t1/rows.py",
    "the adapter's capacity model is unchanged: c_m = max(1, R_m) (Jeff, Y A-54)",
    "sensitivity (b) applies T1's [bot]-suffix rule as written; no GraphQL login has the suffix,"
    " so (b) equals the primary view and is reported as empty (Jeff, Y A-55)",
    "the frontier's y2 is capped at the month's hours, even when the pre-window median is longer",
    "a bootstrap resample that draws no repository with a y2 value is discarded",
    "a repository with no pre-window median is left out of y2; the frontier uses the fallback s",
    "sensitivity (a) counts every non-author, non-bot merger, reviewed or not",
    "a listed agent login counts as an agent only for a Bot account",
)


def load(directory: Path) -> tuple[list[dict[str, str]], ...]:
    """The three CSVs, after every line of MANIFEST.sha256 checks; it must list the CSVs and
    summary.json, whose input pins the T1 runner reads (Fable on #138, N1)."""
    listed = set()
    for line in (directory / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} does not match MANIFEST.sha256")
        listed.add(name)
    if missing := {*CSVS, "summary.json"} - listed:  # the runner reads summary.json's pins
        raise ValueError(f"MANIFEST.sha256 does not list {sorted(missing)}")
    tables = []
    for name in CSVS:
        with (directory / name).open(newline="", encoding="utf-8") as handle:
            tables.append(list(csv.DictReader(handle)))
    return tuple(tables)


def _spread(values: Sequence[float]) -> dict[str, float] | None:
    if not values:
        return None
    qs = np.percentile(values, [0, 10, 25, 50, 75, 90, 100], method="linear")
    return dict(zip(("min", "p10", "p25", "median", "p75", "p90", "max"), map(float, qs),
                    strict=True))  # fmt: skip


def record_values(pre: list[dict[str, str]], post: list[dict[str, str]],
                  stats: list[dict[str, str]]) -> dict[str, Any]:  # fmt: skip
    """The record's p_a and each view's fallback s, which the runner recomputes (T1-2 item 4)."""
    pa = rows.p_a(stats)
    fallbacks = {view: adapter.dev_fallback([scoring.fitted_s(r, pa)
                                             for r in rows.repos(pre, post, stats, view)])
                 for view in rows.VIEWS}  # fmt: skip
    return {"p_a": pa, "fallback_s_hours": fallbacks}


def dry_run(pre: list[dict[str, str]], post: list[dict[str, str]],
            stats: list[dict[str, str]]) -> dict[str, Any]:  # fmt: skip
    pa = rows.p_a(stats)
    report: dict[str, Any] = {"p_a": pa, "views": {}}
    views: dict[str, tuple[Sequence[scoring.Repo], float, float]] = {}
    for view in rows.VIEWS:
        repos = rows.repos(pre, post, stats, view)
        fits = [scoring.fitted_s(r, pa) for r in repos]
        fallback = adapter.dev_fallback(fits)
        rho = [model.utilization(adapter.pre_pool(r.pre, s, scoring.p_h(r), pa))
               for r, s in zip(repos, fits, strict=True) if s is not None]  # fmt: skip
        used = [fallback if s is None else s for s in fits]
        saturated = sum(model.utilization(adapter.pool(m, s, scoring.p_h(r), pa)) >= 1
                        for r, s in zip(repos, used, strict=True) for m in r.post)  # fmt: skip
        report["views"][view] = {
            "repositories": len(repos),
            "fitted": len(rho),
            "fallback_s_hours": fallback,
            "rho_pre": _spread(rho),
            "rho_pre_at_least_0.9": sum(x >= NEAR for x in rho),
            "post_months": sum(len(r.post) for r in repos),
            "post_months_at_or_past_capacity": saturated,
        }
        views[view] = (repos, pa, fallback)
    result = scoring.score(views)
    report["development_only"] = {
        view: {m: out[m] for m in ("y1", "y2")} for view, out in result["views"].items()
    }
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dev.py", description=__doc__)
    parser.add_argument("--dev", type=Path, default=DEV)
    parser.add_argument("--out", type=Path, help="also write the report here")
    parser.add_argument("--record", type=Path, help="also write the unsealing record's file")
    args = parser.parse_args(argv)
    try:
        report = dry_run(*load(args.dev))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"t1 dev: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=1, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    if args.record:
        pins = json.loads((args.dev / "summary.json").read_text(encoding="utf-8"))["inputs_sha256"]
        record = {"hashes": run.code_hashes(REPO), "p_a": report["p_a"], "choices": list(CHOICES),
                  "fallback_s_hours": {v: x["fallback_s_hours"]
                                       for v, x in report["views"].items()},
                  "inputs_sha256": {r: pins[r] for r in run.PINNED}}  # fmt: skip
        args.record.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", "utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
