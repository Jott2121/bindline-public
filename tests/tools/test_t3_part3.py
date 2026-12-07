"""T3 harness test gaps, part 3, IDs TP-01..TP-08 (Fable's deep dive, area 2, item 6).

Each test kills a single-line mutant that TR-01..TR-12 and the harness tests let through: the
pass side of each count (173 of 192, 11 of 12) at exactly its threshold, means over replications
rather than medians, the latest passing T3(0) receipt's scale, the doubling cap, the name of the
configuration the compute branch drops, and a stop in any one configuration stopping the run.
Fake runners only: nothing is simulated, and no frontier output is read before its freeze.
"""

import itertools
import json
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_t3_receipts import logged_root, receipt, unguarded  # noqa: F401 - the fixture by name
from tools.t3 import grid, shock, t30
from tools.t3.oracle import Replication, Station


def reps(values: dict[str, float], spread: float) -> list[Replication]:
    """Thirty replications at the given values, alternating +-spread around each."""
    number, time = values.get("mean_number", 1.0), values.get("mean_time", 1.0)
    out = []
    for sign in (1, -1) * 15:
        e = 1 + sign * spread
        out.append(Replication(1000, 0, values.get("p_wait", 0.5) * e,
                               values.get("mean_wait", 1.0) * e, time * e, number * e,
                               number / time))  # fmt: skip
    return out


def closed_values() -> dict[Station, dict[str, float]]:
    closed: dict[Station, dict[str, float]] = {}
    for config in t30.configs():
        closed.setdefault(config.station, {}).update({c.metric: c.closed for c in config.cases})
    return closed


def test_tp01_a_case_is_judged_on_its_mean_not_its_median() -> None:
    judged = t30.judge([0.0, 0.0, 3.0] * 10, 1.0)
    assert judged["mean"] == 1.0  # the median is 0.0
    assert judged["inside"] is True


def test_tp02_ciws_throughput_and_p90_are_means_over_replications() -> None:
    point = grid.grid()[0]
    skewed = [Replication(10, 0, 0.5, 1.0, 1.0, 1.0, 1.0, p90, rate)
              for p90, rate in ((1.0, 2.0), (1.0, 2.0), (4.0, 8.0)) * 10]  # fmt: skip
    row = grid.run_point(point, 1e5, lambda _s, _h: skewed)
    # medians would be 2.0 and 1.0; a swap of the two would give (2.0, 4.0) (#234, #151 m-1)
    assert (row["ciw_throughput"], row["ciw_p90"]) == (4.0, 2.0)


def test_tp03_the_grid_takes_the_latest_passing_t30_receipts_scale(tmp_path: Path) -> None:
    t30_dir = tmp_path / "data-manifests" / "t3" / "t30"
    t30_dir.mkdir(parents=True)
    for name, passed, scale in (("a", True, 1e5), ("b", True, 2e4), ("c", False, 9.0)):
        body = {"passed": passed, "branch": {"grid_scale": scale}}
        (t30_dir / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    assert grid.grid_scale(tmp_path) == 2e4


def test_tp04_a_case_still_too_wide_stops_after_exactly_six_doublings() -> None:
    assert t30.MAX_DOUBLINGS == 6  # request A-45
    config = t30.configs()[0]
    horizons: list[float] = []

    def wide(station: Station, horizon: float) -> list[Replication]:
        horizons.append(horizon)
        return reps(closed_values()[station], 0.9)

    result = t30.run_config(config, wide)
    assert (result["doublings"], result["stopped_at_cap"], result["passed"]) == (6, True, False)
    assert [h / horizons[0] for h in horizons] == [2.0**k for k in range(7)]  # T..64T


def run_main(tmp: Path, monkeypatch: pytest.MonkeyPatch, wide: str = "",
             pilot: float = 1.0) -> tuple[int, dict[str, Any]]:  # fmt: skip
    """t30.main with no simulation: the pilot takes `pilot` seconds; `wide` never narrows."""
    monkeypatch.setattr(t30, "replicate", lambda *_a: None)
    clock = itertools.count(pilot, pilot)  # not 0, so `- start` counts; 2x is exact (#235 m-5)
    stub = SimpleNamespace(
        perf_counter=lambda: float(next(clock)), strftime=time.strftime, gmtime=time.gmtime
    )  # t30's own clock, not the shared module (#151 m-2)
    monkeypatch.setattr(t30, "time", stub)
    closed, names = closed_values(), {c.name: c.station for c in t30.configs()}

    def runner(station: Station, _horizon: float) -> list[Replication]:
        return reps(closed[station], 0.9 if names.get(wide) == station else 1e-4)

    code = t30.main(runner, tmp)
    return code, json.loads(next(tmp.glob("*.json")).read_text(encoding="utf-8"))


@pytest.mark.usefixtures("unguarded")
def test_tp05_a_slow_pilot_drops_exactly_the_lognormal_rho_09_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = [c.name for c in t30.configs()]
    assert "mg1-lognormal-r0.9" in names
    code, body = run_main(tmp_path, monkeypatch, pilot=20.0)  # 20 s x 750 = 4.2 h > 4 h
    assert body["branch"]["drop_lognormal_0.9"] is True
    assert body["branch"]["dropped"] == ["mg1-lognormal-r0.9"]
    assert [r["config"] for r in body["results"]] == [n for n in names if n != "mg1-lognormal-r0.9"]
    assert code == 0


@pytest.mark.usefixtures("unguarded")
def test_tp05b_a_pilot_of_exactly_four_hours_keeps_every_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, body = run_main(
        tmp_path, monkeypatch, pilot=19.2
    )  # 19.2 s x 750 = 4.0 h, not over (#151 m-3)
    assert body["branch"]["t30_projected_hours"] == 4.0
    assert body["branch"]["drop_lognormal_0.9"] is False
    assert body["branch"]["dropped"] == []


@pytest.mark.usefixtures("unguarded")
def test_tp06_one_configuration_stopped_at_the_cap_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, body = run_main(tmp_path, monkeypatch, wide="mmc-c2-r0.8")
    assert sum(r["stopped_at_cap"] for r in body["results"]) == 1
    assert (body["stopped"], body["passed"], code) == (True, False, 2)


@pytest.mark.usefixtures("unguarded")
def test_tp07_t31_passes_at_exactly_173_cells_within_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The committed receipt's rows, with "within both" set on the first n scored cells."""
    root = logged_root(tmp_path)
    t30_dir = root / "data-manifests" / "t3" / "t30"
    t30_dir.mkdir(parents=True)
    (t30_dir / "a.json").write_text(json.dumps({"passed": True, "branch": {"grid_scale": 1e5}}))
    rows = {r["name"]: r for r in receipt("t31/20261106T230424Z.json")["results"]}
    scored = [name for name, r in rows.items() if r["scored"]]
    assert len(scored) == 192
    out = root / "data-manifests" / "t3" / "t31"
    for allowed, code in ((173, 0), (172, 1)):
        hits = set(scored[:allowed])
        monkeypatch.setattr(grid, "run_point", lambda point, _scale, _runner, h=hits: rows[
            point.name] | {"both": point.name in h})  # fmt: skip
        assert grid.main(grid.run_seeds, root) == code
        body = json.loads(max(out.glob("2*.json")).read_text(encoding="utf-8"))
        assert (body["within_both"], body["scored"], body["passed"]) == (allowed, 192, code == 0)
        for path in out.glob("2*.json"):
            path.unlink()


@pytest.mark.usefixtures("unguarded")
def test_tp08_t32_passes_at_exactly_11_of_12_pools_covered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = logged_root(tmp_path)
    out = root / "data-manifests" / "t3" / "t32"
    out.mkdir(parents=True)
    keep = ("covered", "buffer", "predicted", "upper")
    pools = {(r["step"], r["c"]): {k: v for k, v in r.items() if k not in keep}
             for name in ("calibration-20261108T180537Z.json", "scoring-20261108T181221Z.json")
             for r in receipt(f"t32/{name}")["results"]}  # fmt: skip
    monkeypatch.setattr(shock, "run_pool", lambda s, c, _seeds, _runner: dict(pools[s, c]))
    assert shock.main(["calibrate"], shock.run_seeds, root) == 0
    digest = __import__("hashlib").sha256((out / "buffer.json").read_bytes()).hexdigest()
    (root / "docs" / "adr" / "0023-x.md").write_text(digest, "utf-8")
    for misses, code in ((1, 0), (2, 1)):
        missed = shock.SCORING[:misses]
        monkeypatch.setattr(shock, "covered", lambda r, _a, _b, m=missed: {
            "covered": (r["step"], r["c"]) not in m})  # fmt: skip
        assert shock.main(["score"], shock.run_seeds, root) == code
        body = json.loads(max(out.glob("scoring-*")).read_text(encoding="utf-8"))
        assert (body["covered"], body["passed"]) == (12 - misses, code == 0)
        for path in out.glob("scoring-*"):
            path.unlink()
