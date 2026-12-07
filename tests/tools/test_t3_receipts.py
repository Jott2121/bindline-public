"""The three committed T3 receipts re-scored from their own numbers, IDs TR-01..TR-12.

Fable's deep dive, area 2, item 6: most of the harnesses' protocol constants were unpinned (54 of
84 mutants survived). Each test re-derives a receipt's verdict with the harness code and checks
it against prereg T3's literal numbers, so a changed tolerance, threshold, seed range or grid
would contradict a result already on `main`. Nothing is simulated; only committed receipts are
read (T3 void 1 is about simulator output against the frontier before its freeze, long past).
Two pinned values are the receipt's, not T3's: the pilot seed (COMMON §2) and doublings <= 3.
TR-09..TR-12 (Fable on #134) pin the rules' arithmetic and the three verdict lines in main().
"""

import json
import math
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from tools.t3 import grid, shock, t30
from tools.t3.oracle import AMPLITUDE, DUTY, PERIOD, WARM_UP, Replication, Station

T3 = Path(__file__).resolve().parents[2] / "data-manifests" / "t3"


def receipt(rel: str) -> dict[str, Any]:
    body: dict[str, Any] = json.loads((T3 / rel).read_text(encoding="utf-8"))
    return body


def test_tr01_the_protocol_constants_are_prereg_t3s() -> None:
    assert (t30.T_SCALE, t30.T_CRITICAL, t30.WIDTH, t30.LITTLE) == (1e5, 3.66, 0.05, 0.02)
    assert (t30.T30_HOURS, t30.GRID_HOURS, t30.PILOT_SEED) == (4, 24, 20261022)
    assert t30.SEEDS == grid.SEEDS == range(30)
    assert grid.POOLS == (1, 2, 3, 5, 8, 13, 21, 34)
    assert grid.LEVELS == (0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.98)
    assert grid.SERVICES == {"exponential": 1.0, "lognormal": 2.0}
    assert (grid.ACCEPT, grid.SCORED_MAX, grid.NEEDED, grid.PER_LEVEL) == (0.9, 0.9, 173, 15)
    assert (AMPLITUDE, DUTY, PERIOD, WARM_UP) == (2.0, 0.1, 200.0, 0.1)
    assert (shock.ACCEPT, shock.UTILIZATION, shock.SAFETY) == (0.9, 0.60, 1.2)
    assert (shock.TAIL_FLOOR, shock.NEEDED) == (0.10, 11)
    assert (shock.WARM, shock.STEP_AT, shock.WINDOW, shock.ROLL) == (1000.0, 2000.0, 500.0, 50.0)
    assert [(s, c) for s in (-0.10, -0.20, -0.30) for c in (3, 8, 21)] == shock.CALIBRATION
    assert [(s, c) for s in (-0.15, -0.25, -0.35) for c in (2, 5, 13, 34)] == shock.SCORING
    assert {"calibration": range(100, 130), "scoring": range(200, 230)} == shock.SEEDS


def test_tr02_t30_every_case_rejudged_from_its_mean_and_se() -> None:
    body = receipt("t30/20261103T182930Z.json")
    assert (body["test"], body["passed"], body["stopped"], body["seeds"]) == (
        "T3(0)", True, False, list(range(30)))  # fmt: skip
    configs = {c.name: c for c in t30.configs()}
    assert [r["config"] for r in body["results"]] == list(configs)  # 12 + 9 + 4, in order
    cases = 0
    for result in body["results"]:
        closed = {c.name: c.closed for c in configs[result["config"]].cases}
        assert set(result["cases"]) == set(closed)
        for name, case in result["cases"].items():
            assert case["closed"] == pytest.approx(closed[name], rel=1e-12)
            half = 3.66 * case["se"]
            assert case["half_width"] == pytest.approx(half, rel=1e-12)
            assert half <= 0.05 * abs(case["mean"])
            assert not case["too_wide"]
            assert abs(case["closed"] - case["mean"]) <= half
            assert case["inside"]
            cases += 1
        law = result["little"]
        gap = abs(law["number"] - law["rate_x_time"]) / law["rate_x_time"]
        assert law["gap"] == pytest.approx(gap)
        assert gap <= 0.02
        assert law["passed"]
        assert result["passed"]
        assert not result["stopped_at_cap"]
        assert result["doublings"] <= 3
        cases += 1
    assert cases == 66  # 41 closed-form cases and 25 Little's-law cases (RESULTS)
    assert sum(r["doublings"] for r in body["results"]) == 7


def test_tr03_t30_the_compute_branch_from_the_pilot() -> None:
    branch = receipt("t30/20261103T182930Z.json")["branch"]
    pilot = branch["pilot_seconds"]
    assert branch["t30_projected_hours"] == pytest.approx(pilot * 750 / 3600)
    assert branch["grid_projected_hours"] == pytest.approx(pilot * 7680 / 3600)
    assert t30.branch(pilot) | {"machine": "vm", "dropped": [], "pilot_seed": 20261022} == branch
    assert t30.branch(4 * 3600 / 750 + 1e-9)["drop_lognormal_0.9"] is True
    assert t30.branch(24 * 3600 / 7680 + 1e-9)["grid_scale"] == 2e4


def test_tr04_t31_every_cell_rescored_with_the_frozen_frontier() -> None:
    body = receipt("t31/20261106T230424Z.json")
    points = grid.grid()
    assert [r["name"] for r in body["results"]] == [p.name for p in points]
    assert len(points) == 256
    assert sum(p.scored for p in points) == 192
    for point, cell in zip(points, body["results"], strict=True):
        assert (cell["c"], cell["utilization"]) == (point.c, point.utilization)
        assert (cell["service"], cell["spike"]) == (point.service, point.spike)
        assert point.lam == pytest.approx(point.utilization * 0.9 * point.c, rel=1e-15)
        assert cell["scored"] is (point.utilization <= 0.90)
        rate, p90 = grid.predict(point)
        assert cell["frontier_throughput"] == rate
        assert cell["frontier_p90"] == p90 or not (math.isfinite(p90) or cell["scored"])
        ciw = (cell["ciw_throughput"], cell["ciw_p90"])
        rate_ok = abs(rate - ciw[0]) <= 0.10 * ciw[0]
        p90_ok = math.isfinite(p90) and abs(p90 - ciw[1]) <= max(0.20 * ciw[1], 0.10)
        judged = grid.within((rate, p90), ciw)
        assert (judged["throughput_ok"], judged["p90_ok"]) == (rate_ok, p90_ok)
        assert (cell["throughput_ok"], cell["p90_ok"], cell["both"]) == (
            rate_ok, p90_ok, rate_ok and p90_ok)  # fmt: skip


def test_tr05_t31_the_published_counts_and_region() -> None:
    body = receipt("t31/20261106T230424Z.json")
    scored = [r for r in body["results"] if r["scored"]]
    assert (body["within_both"], body["scored"], body["passed"]) == (118, 192, False)
    assert sum(bool(r["both"]) for r in scored) == 118
    assert all(r["throughput_ok"] for r in body["results"])  # throughput held in 256 of 256
    assert body["region"] == grid.region(body["results"]) == {
        "exponential": None, "lognormal": None}  # fmt: skip
    for service in grid.SERVICES:  # 8 of 16 at 0.50, where 15 are needed (ADR-0022)
        cells = [r for r in scored if r["service"] == service and r["utilization"] == 0.50]
        assert (len(cells), sum(bool(r["both"]) for r in cells)) == (16, 8)
    flat = [r for r in scored if r["service"] == "exponential" and not r["spike"]]
    assert (len(flat), sum(bool(r["both"]) for r in flat)) == (48, 48)
    assert body["seeds"] == list(range(30))
    assert body["grid_scale"] == 1e5


def test_tr06_t32_the_buffer_is_the_calibration_fit() -> None:
    calibration = receipt("t32/calibration-20261108T180537Z.json")
    buffer = receipt("t32/buffer.json")
    results = calibration["results"]
    assert [(r["step"], r["c"]) for r in results] == shock.CALIBRATION
    assert calibration["seeds"] == list(range(100, 130))
    for r in results:
        assert (r["f_pre"], r["f_post"], r["post_mean_wait"]) == shock.frontier(r["c"], r["step"])
    a, b = shock.fit(results)
    # numpy's least squares differs across BLAS builds in the last digits (macOS vs Linux)
    assert (buffer["a"], buffer["b"]) == pytest.approx((a, b), rel=1e-12)
    assert buffer["s"] == 1.2
    assert (round(a, 4), round(b, 4)) == (-0.1258, 1.1326)  # ADR-0023, RESULTS


def test_tr07_t32_every_scoring_pool_recovered_and_six_of_twelve() -> None:
    body, buffer = receipt("t32/scoring-20261108T181221Z.json"), receipt("t32/buffer.json")
    results = body["results"]
    assert [(r["step"], r["c"]) for r in results] == shock.SCORING
    assert body["seeds"] == list(range(200, 230))
    for r in results:
        assert (r["f_pre"], r["f_post"], r["post_mean_wait"]) == shock.frontier(r["c"], r["step"])
        size = 1.2 * (buffer["a"] + buffer["b"] * (r["f_post"] - r["f_pre"]))
        upper = max(2 * r["observed_p90"], r["observed_p90"] + 0.10)
        hit = r["observed_p90"] <= r["f_pre"] + size <= upper
        assert shock.covered(r, buffer["a"], buffer["b"]) == {
            "buffer": size,
            "predicted": r["f_pre"] + size,
            "upper": upper,
            "covered": hit,
        }
        assert (r["buffer"], r["upper"], r["covered"]) == (size, upper, hit)
    assert (body["covered"], body["passed"]) == (6, False)
    assert sum(r["covered"] for r in results) == 6
    over = [(r["step"], r["c"]) for r in results if r["f_pre"] + r["buffer"] > r["upper"]]
    assert over == [(-0.35, 2), (-0.35, 5), (-0.35, 13)]  # RESULTS: the three over-sized pools


def test_tr08_the_rules_at_their_boundaries() -> None:
    """Edges no committed cell sits on: each rule exactly at, and just past, its limit."""
    values = [0.0, 2.0] * 15
    half = t30.judge(values, 1.0)["half_width"]
    assert isinstance(half, float)
    assert t30.judge(values, 1.0 + half)["inside"] is True
    assert t30.judge(values, 1.0 + 1.5 * half)["inside"] is False
    assert grid.within((11.0, 1.0), (10.0, 1.0))["throughput_ok"] is True
    assert grid.within((11.05, 1.0), (10.0, 1.0))["throughput_ok"] is False
    assert grid.within((1.0, 0.10), (1.0, 0.0))["p90_ok"] is True  # the 0.10 floor
    assert grid.within((1.0, 0.105), (1.0, 0.0))["p90_ok"] is False
    assert grid.within((1.0, 1.25), (1.0, 1.0))["p90_ok"] is False  # 20%, not the floor
    assert grid.within((1.2, 1.0), (1.0, 1.0)) | {"throughput_error": 0} == {
        "throughput_error": 0, "throughput_ok": False, "p90_error": 0.0, "p90_ok": True,
        "both": False}  # fmt: skip
    pool = {"f_pre": 1.0, "f_post": 1.0, "observed_p90": 0.5}  # buffer 0: predicted 1.0
    assert shock.covered(pool, 0.0, 0.0)["covered"] is True  # predicted == max(2 x 0.5, 0.6)
    assert shock.covered(pool | {"observed_p90": 0.45}, 0.0, 0.0)["covered"] is False
    assert shock.covered(pool | {"observed_p90": 1.01}, 0.0, 0.0)["covered"] is False


def test_tr09_the_rules_arithmetic_on_both_sides() -> None:
    """Fable on #134, F1 and F3-F6: what TR-08 left one-sided or took from the code itself."""
    assert t30.judge([0.0, 2.0] * 15, 1.0)["half_width"] == pytest.approx(3.66 / math.sqrt(29))
    narrow = [-1.0 - 1e-4, -1.0 + 1e-4] * 15  # a negative mean: the width rule uses |mean|
    assert t30.judge(narrow, -1.0)["too_wide"] is False
    m, d = 0.21238904304000306, 0.015625  # found by search: half-width exactly 5% of the mean
    edge = t30.judge([m - d, m + d] * 15, m)
    assert edge["half_width"] == 0.05 * float(edge["mean"])  # type: ignore[arg-type]
    assert edge["too_wide"] is False  # "at most 5%" passes; only exceeding it doubles the run

    def rep(number: float, rate: float, time: float) -> Replication:
        return Replication(100, 0, 0.5, 1.0, time, number, rate)

    assert t30.little([rep(98.0, 1.0, 100.0)] * 3)["passed"] is True  # 2 / 100, the L x W side
    assert t30.little([rep(97.9, 1.0, 100.0)] * 3)["passed"] is False
    assert grid.within((9.0, 1.0), (10.0, 1.0))["throughput_ok"] is True  # below Ciw too
    assert grid.within((8.95, 1.0), (10.0, 1.0))["throughput_ok"] is False
    assert t30.branch(19.2)["drop_lognormal_0.9"] is False  # exactly 4 h is not "over"
    assert t30.branch(11.25)["grid_scale"] == 1e5  # exactly 24 h is not "over"
    pool = {"f_pre": 1.0, "f_post": 1.0, "observed_p90": 1.0}  # predicted == observed
    assert shock.covered(pool, 0.0, 0.0)["covered"] is True


def logged_root(tmp: Path) -> Path:
    """A throwaway root whose frontier hash is quoted in an ADR (the runners' guard)."""
    (tmp / "src" / "bindline" / "frontier").mkdir(parents=True)
    (tmp / "src" / "bindline" / "frontier" / "model.py").write_text("x = 1\n", "utf-8")
    (tmp / "docs" / "adr").mkdir(parents=True)
    (tmp / "docs" / "adr" / "0020-x.md").write_text(grid.frontier_hash(tmp), "utf-8")
    (tmp / "uv.lock").write_text("lock", "utf-8")
    return tmp


@pytest.fixture
def unguarded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda _test: "tag")
    monkeypatch.setattr("bindline.prereg.manifest.git", lambda *_a: subprocess.CompletedProcess(
        [], 0, b"0" * 40))  # fmt: skip


@pytest.mark.usefixtures("unguarded")
def test_tr10_t31_main_replayed_from_the_receipt_fails_at_118(tmp_path: Path) -> None:
    """The receipt's Ciw means fed back through grid.main give the published verdict."""
    root, body = logged_root(tmp_path), receipt("t31/20261106T230424Z.json")
    t30_dir = root / "data-manifests" / "t3" / "t30"
    t30_dir.mkdir(parents=True)
    (t30_dir / "a.json").write_text(json.dumps({"passed": True, "branch": {"grid_scale": 1e5}}))
    ciw = {(r["c"], r["utilization"], r["service"], r["spike"]): r for r in body["results"]}

    def replay(station: Station, _horizon: float) -> list[Replication]:
        u = round(station.lam / (0.9 * station.c), 2)
        cell = ciw[station.c, u, station.service, station.spike]
        rep = Replication(cell["measured"] // 30, 0, 0.5, 1.0, 1.0, 1.0, station.lam,
                          cell["ciw_p90"], cell["ciw_throughput"])  # fmt: skip
        return [rep] * 30

    assert grid.main(replay, root) == 1
    out = json.loads(next((root / "data-manifests" / "t3" / "t31").glob("2*.json")).read_text())
    assert (out["within_both"], out["scored"], out["passed"]) == (118, 192, False)
    assert out["region"] == {"exponential": None, "lognormal": None}

    def off(station: Station, horizon: float) -> list[Replication]:  # throughput 2x Ciw's
        return [replace(r, throughput=2 * r.throughput) for r in replay(station, horizon)]

    shutil.rmtree(root / "data-manifests" / "t3" / "t31")
    assert grid.main(off, root) == 1  # P90 alone is not "within both"
    out = json.loads(next((root / "data-manifests" / "t3" / "t31").glob("2*.json")).read_text())
    assert out["within_both"] == 0


@pytest.mark.usefixtures("unguarded")
def test_tr11_t32_main_replayed_from_the_receipts_covers_6_of_12(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = logged_root(tmp_path)
    out = root / "data-manifests" / "t3" / "t32"
    out.mkdir(parents=True)
    keep = ("covered", "buffer", "predicted", "upper")
    phases = {
        name: [
            {k: v for k, v in r.items() if k not in keep} for r in receipt(f"t32/{name}")["results"]
        ]
        for name in ("calibration-20261108T180537Z.json", "scoring-20261108T181221Z.json")
    }
    pools = {(r["step"], r["c"]): r for rows in phases.values() for r in rows}
    monkeypatch.setattr(shock, "run_pool", lambda s, c, _seeds, _runner: dict(pools[s, c]))
    assert shock.main(["calibrate"], shock.run_seeds, root) == 0
    fitted = json.loads((out / "buffer.json").read_text())
    committed = receipt("t32/buffer.json")
    assert (fitted["a"], fitted["b"]) == pytest.approx((committed["a"], committed["b"]), rel=1e-12)
    assert fitted["s"] == 1.2
    digest = __import__("hashlib").sha256((out / "buffer.json").read_bytes()).hexdigest()
    (root / "docs" / "adr" / "0023-x.md").write_text(digest, "utf-8")
    assert shock.main(["score"], shock.run_seeds, root) == 1
    scored = json.loads(next(out.glob("scoring-*")).read_text())
    assert (scored["covered"], scored["passed"]) == (6, False)


@pytest.mark.usefixtures("unguarded")
def test_tr12_t30_main_fails_when_one_case_or_one_littles_law_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every case and every configuration's Little's law must hold (T3 Threshold, T3(0))."""
    monkeypatch.setattr(t30, "replicate", lambda *_a: None)  # the timing pilot: no simulation
    closed: dict[Station, dict[str, float]] = {}  # M/M/1 and M/G/1 exponential share stations
    names = {c.name: c.station for c in t30.configs()}
    for config in t30.configs():
        closed.setdefault(config.station, {}).update({c.metric: c.closed for c in config.cases})

    def runner_for(bad: str, broken: str) -> Any:
        def runner(station: Station, _horizon: float) -> list[Replication]:
            v = dict(closed[station])
            if names.get(bad) == station:
                v = {k: x * 1.5 for k, x in v.items()}
            number, time = v.get("mean_number", 1.0), v.get("mean_time", 1.0)
            rate = number / time * (1.5 if names.get(broken) == station else 1.0)
            reps = []
            for sign in (1, -1) * 15:
                e = 1 + sign * 1e-4
                reps.append(
                    Replication(
                        1000,
                        0,
                        v.get("p_wait", 0.5) * e,
                        v.get("mean_wait", 1.0) * e,
                        time * e,
                        number * e,
                        rate,
                    )
                )
            return reps

        return runner

    assert t30.main(runner_for("", ""), tmp_path / "ok") == 0
    assert t30.main(runner_for("mmc-c2-r0.8", ""), tmp_path / "case") == 1
    assert t30.main(runner_for("", "mg1-exponential-r0.5"), tmp_path / "little") == 1
    shutil.rmtree(tmp_path)
