"""T3(2): the frontier plus a fitted shock buffer against Ciw's transient P90 (prereg T3).

A **pool** is a shock size and a pool size c. Every pool runs at utilization 0.60 before the
step (acceptance 0.9, exponential service, no spike), so lam = 0.6 * 0.9 * c; at the step time
the acceptance falls by the step for good (T3, T3(2) shocks).
- Run length: 2,000 time units before the step, the first 1,000 of them warm-up, and 500 after;
  the run then continues until every customer who arrived in the 500-unit window has started
  its first review, and that extension is reported.
- Observed transient P90: the 90th percentile (numpy `linear`) of the first waits of every
  customer arriving in the window, pooled over the pool's 30 replications.
- F_pre and F_post: the frozen frontier's steady-state P90 at the pre- and post-step inputs.
- Buffer: s * (a + b * (F_post - F_pre)), s = 1.2, with a and b fitted by least squares on the
  nine calibration pools, regressing (observed - F_pre) on (F_post - F_pre).
- Covered: observed <= F_pre + buffer <= max(2 * observed, observed + 0.10); pass at 11 of 12.
- Report-only: the pre-step P90 (arrivals in the 1,000 measured units before the step); rolling
  mean waits indexed by arrival time over 50 units (windows wholly after the step); the time to
  reach (first window end at which the rolling mean is within 10% of the frontier's post-step
  mean wait, else not reached); the overshoot (peak rolling mean over that mean, if reached).

Order (T3 steps 5-6; void 2): `calibrate` runs only the nine calibration pools and writes the
fitted a and b to `data-manifests/t3/t32/buffer.json`; `score` refuses (exit 4) unless an ADR
quotes that file's SHA-256, and only then simulates a scoring pool. No other step-change shock
is simulated by this module.

    uv run python tools/t3/shock.py calibrate
    uv run python tools/t3/shock.py score
"""

import hashlib
import json
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import ciw
import numpy as np

from bindline.frontier import model
from tools.t3.grid import ROOT, require_frontier_logged
from tools.t3.oracle import _service

ACCEPT, UTILIZATION, SAFETY, TAIL_FLOOR, NEEDED = 0.9, 0.60, 1.2, 0.10, 11
WARM, STEP_AT, WINDOW, ROLL = 1000.0, 2000.0, 500.0, 50.0
CALIBRATION = [(s, c) for s in (-0.10, -0.20, -0.30) for c in (3, 8, 21)]
SCORING = [(s, c) for s in (-0.15, -0.25, -0.35) for c in (2, 5, 13, 34)]
SEEDS = {"calibration": range(100, 130), "scoring": range(200, 230)}
OUT = ROOT / "data-manifests" / "t3" / "t32"
MAX_HORIZON = 2**17


class StepRouting(ciw.routing.NodeRouting):  # type: ignore[misc]
    """Rework with probability 1 - acceptance, the acceptance falling by `step` at `at`."""

    def __init__(self, step: float, at: float) -> None:
        self.step, self.at = step, at

    def rework(self, now: float) -> float:
        return 1 - ACCEPT - (self.step if now >= self.at else 0.0)

    def next_node(self, _ind: Any) -> Any:
        p = self.rework(self.simulation.current_time)
        return self.simulation.nodes[ciw.random_choice([1, -1], [p, 1 - p])]


def lam(c: int) -> float:
    return UTILIZATION * ACCEPT * c


def _starts(c: int, step: float, seed: int, horizon: float) -> list[tuple[float, float | None]]:
    """(first arrival, first review start or None) for customers arriving from the warm-up's end."""
    ciw.seed(seed)
    sim = ciw.Simulation(ciw.create_network(
        arrival_distributions=[ciw.dists.Exponential(rate=lam(c))],
        service_distributions=[_service("exponential")], number_of_servers=[c],
        routing=ciw.routing.NetworkRouting(routers=[StepRouting(step, STEP_AT)])))  # fmt: skip
    sim.simulate_until_max_time(horizon)
    first: dict[int, tuple[float, float | None]] = {}
    for r in sorted(sim.get_all_records(), key=lambda r: r.arrival_date):
        first.setdefault(r.id_number, (r.arrival_date, r.service_start_date))
    for ind in sim.nodes[1].all_individuals:
        if ind.id_number not in first:
            started = ind.service_start_date if ind.server else None
            first[ind.id_number] = (ind.arrival_date, started)
    return sorted(v for v in first.values() if v[0] >= WARM)


Rows = list[tuple[float, float]]


def replicate(c: int, step: float, seed: int) -> tuple[Rows, float]:
    """Run until every window customer has started (same seed, longer horizon), then return
    (arrival, wait) for customers arriving from the warm-up's end to the window's end, and the
    final horizon (Fable m-2 on #118)."""
    horizon = STEP_AT + 2 * WINDOW
    while True:
        rows = [r for r in _starts(c, step, seed, horizon) if r[0] < STEP_AT + WINDOW]
        if all(start is not None for _, start in rows):
            return [(a, s - a) for a, s in rows if s is not None], horizon
        if horizon >= MAX_HORIZON:
            raise RuntimeError(f"pool c={c} step={step} seed={seed}: window not cleared")
        horizon *= 2


Runner = Callable[[int, float, Sequence[int]], list[tuple[Rows, float]]]


def run_seeds(c: int, step: float, seeds: Sequence[int]) -> list[tuple[Rows, float]]:
    with ProcessPoolExecutor() as pool:
        return list(pool.map(replicate, [c] * len(seeds), [step] * len(seeds), seeds))


def frontier(c: int, step: float) -> tuple[float, float, float]:
    """(F_pre, F_post, post-step mean wait) from the frozen frontier's inputs only."""
    pre = model.Pool(c=c, s=1.0, cv=1.0, lam_h=lam(c), p_h=ACCEPT)
    post = model.Pool(c=c, s=1.0, cv=1.0, lam_h=lam(c), p_h=ACCEPT + step)
    return model.p90_wait(pre), model.p90_wait(post), model.mean_wait(post)


def p90(waits: Sequence[float]) -> float:
    return float(np.percentile(waits, 90, method="linear"))


def rolling(rows: Sequence[tuple[float, float]], target: float) -> dict[str, float | None]:
    """Report-only: time to reach within 10% of `target`, and the overshoot if reached."""
    arrivals, waits = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    means: list[tuple[float, float]] = []
    for end in range(int(STEP_AT + ROLL), int(STEP_AT + WINDOW) + 1):
        inside = (arrivals > end - ROLL) & (arrivals <= end)
        if inside.any():
            means.append((end - STEP_AT, float(waits[inside].mean())))
    reach = next((t for t, m in means if abs(m - target) <= 0.1 * target + 1e-12), None)
    peak = max((m for _, m in means), default=0.0)
    return {"time_to_reach": reach, "overshoot": peak / target if reach is not None else None}


def run_pool(step: float, c: int, seeds: Sequence[int], runner: Runner) -> dict[str, Any]:
    runs = runner(c, step, seeds)
    reps = [rep for rep, _ in runs]
    rows = [r for rep in reps for r in rep]
    extensions = [max(0.0, max((a + w for a, w in rep), default=0.0) - STEP_AT - WINDOW)
                  for rep in reps]  # fmt: skip
    window = [w for a, w in rows if STEP_AT <= a < STEP_AT + WINDOW]
    f_pre, f_post, w_post = frontier(c, step)
    return {
        "step": step,
        "c": c,
        "observed_p90": p90(window),
        "f_pre": f_pre,
        "f_post": f_post,
        "pre_step_p90": p90([w for a, w in rows if a < STEP_AT]),
        "window_customers": len(window),
        "extension_max": max(extensions),
        "extensions": extensions,  # per replication (Fable m-1 on #118)
        "horizons": [horizon for _, horizon in runs],
        "post_mean_wait": w_post,
    } | rolling([(a, w) for a, w in rows if a >= STEP_AT], w_post)


def fit(results: Sequence[dict[str, Any]]) -> tuple[float, float]:
    """Least squares of (observed - F_pre) on (F_post - F_pre), with an intercept."""
    x = np.array([r["f_post"] - r["f_pre"] for r in results])
    y = np.array([r["observed_p90"] - r["f_pre"] for r in results])
    b, a = np.polyfit(x, y, 1)
    return float(a), float(b)


def covered(result: dict[str, Any], a: float, b: float) -> dict[str, Any]:
    buffer = SAFETY * (a + b * (result["f_post"] - result["f_pre"]))
    predicted, observed = result["f_pre"] + buffer, result["observed_p90"]
    upper = max(2 * observed, observed + TAIL_FLOOR)
    return {"buffer": buffer, "predicted": predicted, "upper": upper,
            "covered": observed <= predicted <= upper}  # fmt: skip


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_buffer_logged(root: Path = ROOT) -> tuple[str, str]:
    """T3 void 2: refuse (exit 4) unless an ADR quotes the buffer file's SHA-256. Returns the
    hash and the quoting ADR's path."""
    path = root / "data-manifests" / "t3" / "t32" / "buffer.json"
    digest = _sha(path) if path.exists() else ""
    adrs = sorted((root / "docs" / "adr").glob("*.md"))
    quoting = [p for p in adrs if digest and digest in p.read_text(encoding="utf-8")]
    if not quoting:
        print("T3(2) refused: the buffer's hash is in no ADR (T3, void 2)", file=sys.stderr)
        raise SystemExit(4)
    return digest, quoting[0].relative_to(root).as_posix()


def _write(out: Path, name: str, body: dict[str, Any]) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    path.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def main(argv: Sequence[str], runner: Runner = run_seeds, root: Path = ROOT) -> int:
    from bindline.prereg.guard import require_frozen  # noqa: PLC0415 - first call of the run
    from bindline.prereg.manifest import git  # noqa: PLC0415

    if list(argv) not in (["calibrate"], ["score"]):
        print("usage: shock.py calibrate | score", file=sys.stderr)
        return 2
    phase = "calibration" if argv[0] == "calibrate" else "scoring"
    tag = require_frozen("T3")
    digest, frontier_adr = require_frontier_logged(root)
    out = root / "data-manifests" / "t3" / "t32"
    if phase == "calibration" and (out / "buffer.json").exists():
        print("T3(2) refused: the buffer is already fitted", file=sys.stderr)
        return 4
    buffer = require_buffer_logged(root) if phase == "scoring" else None
    seeds = SEEDS[phase]
    pools = CALIBRATION if buffer is None else SCORING
    try:
        results = [run_pool(s, c, seeds, runner) for s, c in pools]
    except RuntimeError as exc:  # the horizon cap: a refusal, not a traceback (Fable m-4)
        print(f"T3(2) refused: {exc}", file=sys.stderr)
        return 4
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    receipt: dict[str, Any] = {"test": "T3(2)", "phase": phase, "tag": tag, "frontier_hash": digest,
        "frontier_adr": frontier_adr,
        "commit": git(root, "rev-parse", "HEAD").stdout.decode().strip(),
        "uv_lock_sha256": _sha(root / "uv.lock"), "seeds": list(seeds), "results": results,
        "utc": stamp}  # fmt: skip
    if buffer is None:
        a, b = fit(results)
        receipt |= {"a": a, "b": b, "s": SAFETY}
        path = _write(out, f"calibration-{stamp}.json", receipt)
        _write(out, "buffer.json", {"a": a, "b": b, "s": SAFETY, "calibration": _sha(path)})
        print(f"T3(2) calibration: a={a:.6g} b={b:.6g}: {path}")
        return 0
    fitted = json.loads((out / "buffer.json").read_text(encoding="utf-8"))
    results = [r | covered(r, fitted["a"], fitted["b"]) for r in results]
    count = sum(bool(r["covered"]) for r in results)
    receipt |= {"buffer_sha256": buffer[0], "buffer_adr": buffer[1], "results": results,
                "covered": count,
                "passed": count >= NEEDED}  # fmt: skip
    path = _write(out, f"scoring-{stamp}.json", receipt)
    print(f"T3(2) {'pass' if receipt['passed'] else 'FAIL'} ({count}/12): {path}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
