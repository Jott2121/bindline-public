"""T3(0): the Ciw oracle against the closed forms (prereg T3, Threshold, Data and Analysis).

Order (T3, Order of work, step 1; Seal rule 2(b) as amended by Y A-44, so the lead may read this):
1. The runner guard (COMMON §2), then the timing pilot: one M/M/1 replication at rho = 0.9 for
   T = 1e5 / lam, seed 20261022 (COMMON §2's default; T3 states none), timed on this box.
2. The pre-declared compute branch: pilot x 750 over 4 h drops the lognormal case at rho = 0.9
   from T3(0); pilot x 7,680 over 24 h shortens the grid to T = 2e4 / lam. Both are recorded.
3. The 25 configurations x seeds 0-29. A case passes if its closed form lies inside the
   replication mean ± 3.66 SE and that half-width is at most 5% of the mean; a wider case is not
   failed: it is judged at the first run, doubling the length with the same seeds, where it is
   narrow enough, and every run is kept. Still too wide after 6 doublings stops the run (exit 2),
   which is not a Fail. A Little's-law case passes if L and (arrivals / measured time) x W differ
   by at most 2%.
4. The receipt: `data-manifests/t3/t30/<UTC stamp>.json`, with the seeds, the uv.lock SHA-256 and
   the commit.

    uv run python tools/t3/t30.py
"""

import hashlib
import json
import math
import platform
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.t3 import closed
from tools.t3.oracle import Replication, Station, replicate

ROOT = Path(__file__).resolve().parents[2]
SEEDS = range(30)
T_SCALE, T_CRITICAL, WIDTH, LITTLE = 1e5, 3.66, 0.05, 0.02
PILOT_SEED = 20261022  # COMMON §2's seed where a protocol states none; T3 states none for the pilot
T30_HOURS, GRID_HOURS = 4, 24  # the compute branch's limits
MAX_DOUBLINGS = 6  # still too wide after this many: the run stops, not a Fail (request A-45)


@dataclass(frozen=True)
class Case:
    name: str
    metric: str  # a Replication field
    closed: float


@dataclass(frozen=True)
class Config:
    name: str
    station: Station
    cases: tuple[Case, ...]


def configs() -> list[Config]:
    """T3, Data, T3(0) cases: 12 M/M/c, 9 M/G/1 and 4 Jackson configurations."""
    out = []
    for c in (1, 2, 5, 10):
        for rho in (0.5, 0.8, 0.9):
            lam = rho * c
            out.append(Config(f"mmc-c{c}-r{rho}", Station(c, lam, "exponential"), (
                Case("p_wait", "p_wait", closed.erlang_c(c, lam)),
                Case("wait", "mean_wait", closed.mmc_mean_wait(c, lam)))))  # fmt: skip
    for service, cv in (("deterministic", 0.0), ("exponential", 1.0), ("lognormal", 2.0)):
        for rho in (0.5, 0.8, 0.9):
            wait = Case("wait", "mean_wait", closed.mg1_mean_wait(rho, 1.0, cv))
            out.append(Config(f"mg1-{service}-r{rho}", Station(1, rho, service), (wait,)))
    for c in (1, 5):
        for p in (0.1, 0.3):
            lam = 0.8 * c * (1 - p)  # effective utilization 0.8
            number, stay = closed.jackson_rework(c, lam, p)
            pair = (Case("number", "mean_number", number), Case("time", "mean_time", stay))
            out.append(Config(f"jackson-c{c}-p{p}", Station(c, lam, "exponential", p), pair))
    return out


def judge(values: Sequence[float], target: float) -> dict[str, object]:
    """One case: mean, SE, half-width, inside, and whether it is too wide to judge."""
    mean = statistics.fmean(values)
    se = statistics.stdev(values) / math.sqrt(len(values))
    half = T_CRITICAL * se
    return {"mean": mean, "se": se, "half_width": half, "closed": target,
            "inside": abs(target - mean) <= half, "too_wide": half > WIDTH * abs(mean)}  # fmt: skip


def little(reps: Sequence[Replication]) -> dict[str, object]:
    """The Little's-law case: L against (arrivals / measured time) x W, within 2%."""
    number = statistics.fmean(r.mean_number for r in reps)
    rate_time = statistics.fmean(r.arrival_rate for r in reps) * statistics.fmean(
        r.mean_time for r in reps)  # fmt: skip
    gap = abs(number - rate_time) / rate_time
    return {"number": number, "rate_x_time": rate_time, "gap": gap, "passed": gap <= LITTLE}


Runner = Callable[[Station, float], list[Replication]]


def run_seeds(station: Station, horizon: float) -> list[Replication]:
    with ProcessPoolExecutor() as pool:
        return list(pool.map(replicate, [station] * len(SEEDS), SEEDS, [horizon] * len(SEEDS)))


def run_config(config: Config, runner: Runner = run_seeds) -> dict[str, object]:
    """A configuration's cases. Each case is judged at the first run where it is not too wide;
    the run length doubles, with the same seeds, only while some case is still too wide, and
    every run's judgements are kept (T3, Allowed deviations: every run is reported)."""
    horizon = T_SCALE / config.station.lam
    final: dict[str, dict[str, object]] = {}
    history: list[dict[str, object]] = []
    while True:
        reps = runner(config.station, horizon)
        now = {c.name: judge([getattr(r, c.metric) for r in reps], c.closed) for c in config.cases}
        history.append({"horizon": horizon, "cases": now})
        final |= {k: v for k, v in now.items() if k not in final and not v["too_wide"]}
        if len(final) == len(config.cases) or len(history) > MAX_DOUBLINGS:
            break
        horizon *= 2
    stopped = len(final) < len(config.cases)  # still too wide at the cap: a stop, not a Fail
    law = little(reps)
    passed = not stopped and all(v["inside"] for v in final.values()) and bool(law["passed"])
    unstarted = sum(r.unstarted for r in reps)
    return {"config": config.name, "station": asdict(config.station), "cases": final,
            "doublings": len(history) - 1, "history": history, "stopped_at_cap": stopped,
            "unstarted": unstarted, "little": law, "passed": passed}  # fmt: skip


def branch(pilot: float) -> dict[str, object]:
    """T3's pre-declared compute branch from the pilot time in seconds."""
    t30_hours, grid_hours = pilot * 750 / 3600, pilot * 7680 / 3600
    return {"pilot_seconds": pilot, "t30_projected_hours": t30_hours,
            "grid_projected_hours": grid_hours, "drop_lognormal_0.9": t30_hours > T30_HOURS,
            "grid_scale": 2e4 if grid_hours > GRID_HOURS else 1e5}  # fmt: skip


def main(runner: Runner = run_seeds, out_dir: Path = ROOT / "data-manifests" / "t3" / "t30") -> int:
    from bindline.prereg.guard import require_frozen  # noqa: PLC0415 - first call of the run
    from bindline.prereg.manifest import git  # noqa: PLC0415

    tag = require_frozen("T3")
    start = time.perf_counter()
    replicate(Station(1, 0.9, "exponential"), PILOT_SEED, T_SCALE / 0.9)
    choice = branch(time.perf_counter() - start) | {"pilot_seed": PILOT_SEED,
                                                    "machine": platform.node()}  # fmt: skip
    drop = {"mg1-lognormal-r0.9"} if choice["drop_lognormal_0.9"] else set()
    chosen = [c for c in configs() if c.name not in drop]
    results = [run_config(c, runner) for c in chosen]
    commit = git(ROOT, "rev-parse", "HEAD").stdout.decode().strip()
    receipt = {"test": "T3(0)", "tag": tag, "commit": commit,
               "uv_lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
               "branch": choice | {"dropped": sorted(drop)}, "seeds": list(SEEDS),
               "little_reading": "mean L against (mean arrival rate) x (mean W) over replications",
               "results": results, "passed": all(r["passed"] for r in results),
               "stopped": any(r["stopped_at_cap"] for r in results),
               "utc": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{receipt['utc']}.json"
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if receipt["stopped"]:
        print(f"T3(0) STOPPED (a case too wide after {MAX_DOUBLINGS} doublings): {path}")
        return 2
    print(f"T3(0) {'pass' if receipt['passed'] else 'FAIL'}: {path}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
