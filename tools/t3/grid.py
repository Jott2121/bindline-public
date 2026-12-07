"""T3(1): the frozen frontier against the Ciw oracle on the pre-registered grid (prereg T3).

Order (T3, Order of work; CONTRIBUTING, Seal rule 2(b) and 3):
1. Step 2 commits this code and the grid list, `data-manifests/t3/t31/grid.csv`. No grid
   configuration is simulated before step 3.
2. Step 3: the frontier's hash, `frontier_hash()`, is quoted in an ADR merged to `main`.
3. Step 4, `main`: the runner guard (COMMON §2), then a refusal unless an ADR under `docs/adr/`
   quotes the current frontier hash; then the 256 configurations x seeds 0-29 at the run length
   from T3(0)'s compute branch, each scored against the frontier, and the receipt
   `data-manifests/t3/t31/<UTC stamp>.json`.

The frontier receives only c, the external arrival rate, the mean service time, the service
CV, the acceptance probability and, with a spike, the amplitude, duty and period; never
simulator output (T3, Frontier inputs).

    uv run python tools/t3/grid.py            # step 4 only
    uv run python tools/t3/grid.py --list     # rewrite the committed grid list
"""

import csv
import hashlib
import json
import math
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bindline.frontier import model, spike
from tools.t3.oracle import AMPLITUDE, DUTY, PERIOD, Replication, Station, replicate

ROOT = Path(__file__).resolve().parents[2]
LIST = ROOT / "data-manifests" / "t3" / "t31" / "grid.csv"
POOLS = (1, 2, 3, 5, 8, 13, 21, 34)
LEVELS = (0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.98)
SERVICES = {"exponential": 1.0, "lognormal": 2.0}  # service -> CV
ACCEPT, SCORED_MAX, NEEDED, PER_LEVEL = 0.9, 0.9, 173, 15
SEEDS = range(30)
FIELDS = ("name", "c", "utilization", "service", "spike", "lam", "scored")


@dataclass(frozen=True)
class Point:
    c: int
    utilization: float
    service: str
    spike: bool

    @property
    def name(self) -> str:
        shape = "spike" if self.spike else "flat"
        return f"c{self.c}-u{self.utilization:.2f}-{self.service}-{shape}"

    @property
    def lam(self) -> float:
        """External arrival rate: utilization = lam / (p * c * mu), mu = 1 (T3, Acceptance)."""
        return self.utilization * ACCEPT * self.c

    @property
    def scored(self) -> bool:
        return self.utilization <= SCORED_MAX

    def station(self) -> Station:
        return Station(self.c, self.lam, self.service, rework=0.1, spike=self.spike)


def grid() -> list[Point]:
    """T3, Data, T3(1) grid: 8 pool sizes x 8 levels x 2 services x 2 spike settings."""
    spikes = (False, True)
    return [Point(c, u, s, k) for c in POOLS for u in LEVELS for s in SERVICES for k in spikes]


def rows(points: Sequence[Point]) -> list[dict[str, str]]:
    return [{"name": p.name, "c": str(p.c), "utilization": f"{p.utilization:.2f}",
             "service": p.service, "spike": str(p.spike).lower(), "lam": repr(p.lam),
             "scored": str(p.scored).lower()} for p in points]  # fmt: skip


def write_list(path: Path = LIST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows(grid()))


def predict(point: Point) -> tuple[float, float]:
    """The frontier's (throughput, P90 wait) from the configuration's inputs only."""
    pool = model.Pool(c=point.c, s=1.0, cv=SERVICES[point.service], lam_h=point.lam, p_h=ACCEPT)
    if point.spike:
        surge = spike.Spike(AMPLITUDE, DUTY, PERIOD)
        return spike.spike_throughput(pool, surge), spike.spike_p90(pool, surge)
    return model.throughput(pool), model.p90_wait(pool)


def within(frontier: tuple[float, float], ciw: tuple[float, float]) -> dict[str, object]:
    """T3, Threshold: throughput within 10% of Ciw, P90 within max(20% of Ciw, 0.10)."""
    (f_rate, f_p90), (c_rate, c_p90) = frontier, ciw
    rate_ok = abs(f_rate - c_rate) <= 0.10 * c_rate
    p90_ok = math.isfinite(f_p90) and abs(f_p90 - c_p90) <= max(0.20 * c_p90, 0.10)
    return {"throughput_error": f_rate - c_rate, "throughput_ok": rate_ok,
            "p90_error": f_p90 - c_p90 if math.isfinite(f_p90) else None, "p90_ok": p90_ok,
            "both": rate_ok and p90_ok}  # fmt: skip


def region(results: Sequence[dict[str, object]]) -> dict[str, float | None]:
    """T3, Validated region: per service, the largest level u_v with every level up to it
    holding at least 15 of its 16 configurations within both tolerances; None if 0.50 fails."""
    out: dict[str, float | None] = {}
    for service in SERVICES:
        u_v = None
        for level in LEVELS:
            cells = [r for r in results if r["service"] == service and r["utilization"] == level]
            if sum(bool(r["both"]) for r in cells) < PER_LEVEL:
                break
            u_v = level
        out[service] = u_v
    return out


Runner = Callable[[Station, float], list[Replication]]


def run_seeds(station: Station, horizon: float) -> list[Replication]:
    with ProcessPoolExecutor() as pool:
        return list(pool.map(replicate, [station] * len(SEEDS), SEEDS, [horizon] * len(SEEDS)))


def run_point(point: Point, scale: float, runner: Runner = run_seeds) -> dict[str, object]:
    reps = runner(point.station(), scale / point.lam)
    ciw = (statistics.fmean(r.throughput for r in reps), statistics.fmean(r.p90_wait for r in reps))
    f_rate, f_p90 = predict(point)
    return {"name": point.name, "c": point.c, "utilization": point.utilization,
            "service": point.service, "spike": point.spike, "scored": point.scored,
            "ciw_throughput": ciw[0], "ciw_p90": ciw[1], "frontier_throughput": f_rate,
            "frontier_p90": f_p90 if math.isfinite(f_p90) else None,
            "measured": sum(r.measured for r in reps), "unstarted": sum(r.unstarted for r in reps),
            } | within((f_rate, f_p90), ciw)  # fmt: skip


def frontier_hash(root: Path = ROOT) -> str:
    """SHA-256 of `sha256sum src/bindline/frontier/*.py` run at the repository root."""
    files = sorted((root / "src" / "bindline" / "frontier").glob("*.py"))
    if not files:  # Fable m-1 on #107, exit 4 as the other refusals (Fable m-2 on #108)
        print("T3(1) refused: no frontier files to hash", file=sys.stderr)
        raise SystemExit(4)
    lines = "".join(
        f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(root).as_posix()}\n"
        for f in files
    )
    return hashlib.sha256(lines.encode()).hexdigest()


def require_frontier_logged(root: Path = ROOT) -> tuple[str, str]:
    """T3 void 1: refuse (exit 4) unless an ADR quotes the current frontier hash and HEAD is on
    `origin/main`, so the ADR is merged (COMMON, "in the kill-log"). Returns (hash, ADR path)."""
    from bindline.prereg.manifest import git  # noqa: PLC0415

    digest = frontier_hash(root)
    adrs = sorted((root / "docs" / "adr").glob("*.md"))
    quoting = [p for p in adrs if digest in p.read_text(encoding="utf-8")]
    if not quoting:
        print(f"T3(1) refused: frontier hash {digest} is in no ADR (T3, void 1)", file=sys.stderr)
        raise SystemExit(4)
    if git(root, "merge-base", "--is-ancestor", "HEAD", "origin/main").returncode != 0:
        print("T3(1) refused: HEAD is not on origin/main (fetch it first)", file=sys.stderr)
        raise SystemExit(4)
    return digest, quoting[0].relative_to(root).as_posix()


def grid_scale(root: Path = ROOT) -> float:
    """The run-length scale from the passing T3(0) receipt's compute branch."""
    paths = sorted((root / "data-manifests" / "t3" / "t30").glob("*.json"))
    passing = [r for p in paths if (r := json.loads(p.read_text(encoding="utf-8")))["passed"]]
    if not passing:
        raise SystemExit("T3(1) refused: no passing T3(0) receipt")
    return float(passing[-1]["branch"]["grid_scale"])


def main(runner: Runner = run_seeds, root: Path = ROOT) -> int:
    from bindline.prereg.guard import require_frozen  # noqa: PLC0415 - first call of the run
    from bindline.prereg.manifest import git  # noqa: PLC0415

    tag = require_frozen("T3")
    digest, adr = require_frontier_logged(root)
    scale = grid_scale(root)
    results = [run_point(p, scale, runner) for p in grid()]
    scored = [r for r in results if r["scored"]]
    count = sum(bool(r["both"]) for r in scored)
    receipt = {"test": "T3(1)", "tag": tag, "frontier_hash": digest, "frontier_adr": adr,
               "grid_scale": scale,
               "commit": git(root, "rev-parse", "HEAD").stdout.decode().strip(),
               "uv_lock_sha256": hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest(),
               "seeds": list(SEEDS), "within_both": count, "scored": len(scored),
               "passed": count >= NEEDED, "region": region(results), "results": results,
               "utc": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}  # fmt: skip
    out_dir = root / "data-manifests" / "t3" / "t31"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{receipt['utc']}.json"
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"T3(1) {'pass' if receipt['passed'] else 'FAIL'} ({count}/{len(scored)}): {path}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        write_list()
        sys.exit(0)
    sys.exit(main())
