"""Tests for tools/t3/grid.py and the oracle's T3(1) measures, IDs G-01..G-08 (prereg T3).

No grid configuration is simulated (T3, Order of work, step 2; void 1): the oracle checks use
stations off the grid on development seeds 906-909, and the runner tests use fake runners.
"""

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest
from tools.t3 import closed, grid
from tools.t3.oracle import Replication, Station, replicate


def off_grid(station: Station) -> Station:
    on = {(p.c, round(p.lam, 9), p.service, p.spike) for p in grid.grid()}
    assert (station.c, round(station.lam, 9), station.service, station.spike) not in on
    return station


def test_g01_the_grid_is_t3s_and_the_committed_list_matches() -> None:
    points = grid.grid()
    assert len(points) == 256
    assert sum(p.scored for p in points) == 192
    assert len({p.name for p in points}) == 256
    point = grid.Point(5, 0.8, "lognormal", spike=True)
    assert point.lam == pytest.approx(0.8 * 0.9 * 5)  # utilization = lam / (p c mu)
    assert point.station() == Station(5, point.lam, "lognormal", rework=0.1, spike=True)
    text = grid.LIST.read_text(encoding="utf-8").splitlines()
    assert text[0] == ",".join(grid.FIELDS)
    assert [line.split(",") for line in text[1:]] == [list(r.values()) for r in grid.rows(points)]


def test_g02_the_frontier_gets_only_the_configurations_inputs() -> None:
    flat = grid.predict(grid.Point(2, 0.5, "exponential", spike=False))
    assert flat[0] == pytest.approx(0.5 * 0.9 * 2)  # a stable queue's throughput is its arrivals
    a = 0.5 * 2  # offered load lam / p
    c_wait = closed.erlang_c(2, a)  # T3(0)'s independent Erlang C
    assert flat[1] == pytest.approx(math.log(c_wait / 0.1) / (2 - a) if c_wait > 0.1 else 0.0)
    surge = grid.predict(grid.Point(2, 0.5, "exponential", spike=True))
    assert surge[0] == pytest.approx(1.1 * 0.9)  # 1.1 x the base rate (T3, Definitions)
    assert grid.predict(grid.Point(8, 0.98, "lognormal", spike=True))[1] == math.inf


def test_g03_the_tolerances_are_t3s() -> None:
    assert grid.within((1.09, 1.19), (1.0, 1.0))["both"] is True
    assert grid.within((1.11, 1.0), (1.0, 1.0))["throughput_ok"] is False
    assert grid.within((1.0, 1.21), (1.0, 1.0))["p90_ok"] is False
    assert grid.within((1.0, 0.1), (1.0, 0.0))["p90_ok"] is True  # the 0.10 floor
    assert grid.within((1.0, 0.11), (1.0, 0.0))["p90_ok"] is False
    unbounded = grid.within((1.0, math.inf), (1.0, 50.0))
    assert unbounded["p90_error"] is None
    assert unbounded["both"] is False


def test_g04_the_validated_region_stops_at_the_first_short_level() -> None:
    def cells(service: str, misses: dict[float, int]) -> list[dict[str, object]]:
        return [{"service": service, "utilization": u, "both": i >= misses.get(u, 0)}
                for u in grid.LEVELS for i in range(16)]  # fmt: skip

    results = cells("exponential", {0.85: 2, 0.95: 1}) + cells("lognormal", {0.5: 2})
    assert grid.region(results) == {"exponential": 0.80, "lognormal": None}
    assert grid.region(cells("exponential", {}) + cells("lognormal", {0.98: 1})) == {
        "exponential": 0.98, "lognormal": 0.98}  # fmt: skip


def test_g05_the_frontier_hash_is_sha256sums() -> None:
    """`sha256sum src/bindline/frontier/*.py | sha256sum` at the root gives the same hash."""
    files = sorted(p.relative_to(grid.ROOT).as_posix()
                   for p in (grid.ROOT / "src" / "bindline" / "frontier").glob("*.py"))  # fmt: skip
    tool = shutil.which("sha256sum")
    assert tool is not None
    out = subprocess.run([tool, *files], cwd=grid.ROOT, capture_output=True, check=True)  # noqa: S603
    assert grid.frontier_hash() == hashlib.sha256(out.stdout).hexdigest()


def test_g06_no_simulation_before_the_hash_is_in_an_adr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def runner(_station: Station, _horizon: float) -> list[Replication]:
        raise AssertionError("no grid configuration may run before the freeze")

    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda _test: "tag")
    (tmp_path / "src" / "bindline" / "frontier").mkdir(parents=True)
    (tmp_path / "src" / "bindline" / "frontier" / "model.py").write_text("x = 1\n", "utf-8")
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0099-x.md").write_text("an older hash " + "e" * 64, "utf-8")
    with pytest.raises(SystemExit) as stop:
        grid.main(runner, tmp_path)
    assert stop.value.code == 4
    assert not (tmp_path / "data-manifests").exists()


def test_g07_a_logged_hash_runs_and_scores_every_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "src" / "bindline" / "frontier").mkdir(parents=True)
    (tmp_path / "src" / "bindline" / "frontier" / "model.py").write_text("x = 1\n", "utf-8")
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0099-x.md").write_text(grid.frontier_hash(tmp_path), "utf-8")
    t30 = tmp_path / "data-manifests" / "t3" / "t30"
    t30.mkdir(parents=True)
    (t30 / "a.json").write_text(json.dumps({"passed": True, "branch": {"grid_scale": 100.0}}))
    (tmp_path / "uv.lock").write_text("lock", encoding="utf-8")
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda _test: "tag")
    monkeypatch.setattr("bindline.prereg.manifest.git", lambda *_a: subprocess.CompletedProcess(
        [], 0, b"0" * 40))  # fmt: skip
    monkeypatch.setattr(grid, "predict", lambda p: (p.lam * (1.1 if p.spike else 1.0), 1.0))
    horizons: list[float] = []  # predict is stubbed: G-02 checks it; this checks the plumbing

    def runner(station: Station, horizon: float) -> list[Replication]:
        horizons.append(horizon * station.lam)
        rate = station.lam * (1.1 if station.spike else 1.0)
        return [Replication(100, 0, 0.5, 1.0, 2.0, 1.0, rate, 0.0, rate)] * 30

    assert grid.main(runner, tmp_path) in (0, 1)
    receipt = json.loads(next((tmp_path / "data-manifests" / "t3" / "t31").iterdir()).read_text())
    assert len(receipt["results"]) == 256
    assert receipt["scored"] == 192
    assert receipt["frontier_hash"] == grid.frontier_hash(tmp_path)
    assert receipt["frontier_adr"] == "docs/adr/0099-x.md"
    assert receipt["results"][0]["measured"] == 3000
    assert horizons == pytest.approx([100.0] * 256)  # T = scale / lam


def test_g07b_off_main_or_with_no_frontier_files_it_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fable m-1 on #107: HEAD must be on origin/main, and an empty frontier is no hash."""
    with pytest.raises(SystemExit) as empty:
        grid.frontier_hash(tmp_path)
    assert empty.value.code == 4
    (tmp_path / "src" / "bindline" / "frontier").mkdir(parents=True)
    (tmp_path / "src" / "bindline" / "frontier" / "model.py").write_text("x = 1\n", "utf-8")
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0099-x.md").write_text(grid.frontier_hash(tmp_path), "utf-8")
    monkeypatch.setattr("bindline.prereg.manifest.git", lambda *_a: subprocess.CompletedProcess(
        [], 1, b""))  # fmt: skip
    with pytest.raises(SystemExit) as stop:
        grid.require_frontier_logged(tmp_path)
    assert stop.value.code == 4
    with pytest.raises(ValueError, match="finite horizon"):
        replicate(Station(c=4, lam=1.0, service="exponential", spike=True), 909, math.inf)


def test_g08_the_oracle_measures_p90_throughput_and_the_spike() -> None:
    station = off_grid(Station(c=2, lam=0.6, service="exponential", rework=0.1))
    rep = replicate(station, 906, 40000.0)
    assert rep.throughput == pytest.approx(0.6, rel=0.03)  # stable: accepted rate = arrivals
    a = 0.6 / 0.9  # the review stream is M/M/2 at lam / p (Jackson)
    c_wait = closed.erlang_c(2, a)
    assert rep.p90_wait == pytest.approx(math.log(c_wait / 0.1) / (2 - a), rel=0.15)
    surged = replicate(off_grid(Station(c=4, lam=1.0, service="exponential", spike=True)), 907,
                       40000.0)  # fmt: skip
    assert surged.arrival_rate == pytest.approx(1.1, rel=0.03)  # 1 + 0.1 x (2 - 1)
    assert surged.measured == pytest.approx(1.1 * 36000, rel=0.03)
    assert replicate(station, 908, 4000.0) == replicate(station, 908, 4000.0)
    spiky = Station(c=4, lam=1.0, service="exponential", spike=True)
    assert replicate(spiky, 909, 4000.0) == replicate(spiky, 909, 4000.0)
