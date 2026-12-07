"""Tests for tools/t3/t30.py, IDs R-01..R-06 (prereg T3, Threshold and Analysis, T3(0)).

No simulation: a fake runner stands in for Ciw, so no seed is drawn here.
"""

from pathlib import Path

import pytest
from tools.t3 import t30
from tools.t3.oracle import Replication, Station


def test_r01_the_case_list_is_t3s() -> None:
    configs = t30.configs()
    assert len(configs) == 25
    assert sum(len(c.cases) for c in configs) + len(configs) == 66  # with one Little case each
    names = {c.name for c in configs}
    assert {"mmc-c10-r0.9", "mg1-lognormal-r0.9", "jackson-c5-p0.3"} <= names
    jackson = next(c for c in configs if c.name == "jackson-c1-p0.1")
    assert jackson.station.lam == pytest.approx(0.8 * 0.9)  # effective utilization 0.8


def test_r02_judge_applies_the_interval_and_the_width_rule() -> None:
    tight = t30.judge([10.0, 10.1, 9.9] * 10, 10.0)
    assert tight["inside"] is True
    assert tight["too_wide"] is False
    assert t30.judge([10.0, 10.1, 9.9] * 10, 11.0)["inside"] is False
    assert t30.judge([1.0, 30.0] * 15, 15.5)["too_wide"] is True


def test_r03_littles_case_allows_two_percent() -> None:
    def rep(number: float) -> Replication:
        return Replication(100, 0, 0.5, 1.0, 2.0, number, 0.5)

    assert t30.little([rep(1.01)] * 3)["passed"] is True
    assert t30.little([rep(1.03)] * 3)["passed"] is False


def test_r04_a_too_wide_case_doubles_the_run_with_the_same_seeds() -> None:
    horizons: list[float] = []

    def runner(_station: Station, horizon: float) -> list[Replication]:
        horizons.append(horizon)
        spread = 5.0 if len(horizons) == 1 else 0.01
        return [Replication(100, 0, 0.5, 1.0 + spread * (i % 2), 2.0, 1.0, 0.5) for i in range(30)]

    config = t30.Config("x", Station(1, 0.5, "exponential"), (t30.Case("wait", "mean_wait", 1.0),))
    result = t30.run_config(config, runner)
    assert horizons == [2e5, 4e5]
    assert result["doublings"] == 1


def test_r04b_a_case_is_judged_at_its_first_narrow_run_and_every_run_is_kept() -> None:
    """Fable B1 on #105: A is narrow and outside at T; B is too wide at T; both narrow at 2T."""

    def runner(_station: Station, horizon: float) -> list[Replication]:
        first = horizon == 2e5
        wait = 3.0 if first else 1.0  # A: outside at T, inside at 2T
        spread = 0.4 if first else 0.001  # B: too wide at T, narrow and inside at 2T
        return [Replication(100, 0, 0.5 + spread * (1 if i % 2 else -1), wait, 2.0, 1.0, 0.5)
                for i in range(30)]  # fmt: skip

    pair = (t30.Case("a", "mean_wait", 1.0), t30.Case("b", "p_wait", 0.5))
    config = t30.Config("x", Station(1, 0.5, "exponential"), pair)
    result = t30.run_config(config, runner)
    assert result["doublings"] == 1
    cases = result["cases"]
    assert isinstance(cases, dict)
    assert cases["a"]["inside"] is False  # judged at T, not re-judged at 2T
    assert result["passed"] is False
    assert len(result["history"]) == 2  # type: ignore[arg-type]


def test_r04c_still_too_wide_at_the_cap_is_a_stop_not_a_fail() -> None:
    def runner(_station: Station, _horizon: float) -> list[Replication]:
        return [Replication(100, 0, 0.5, 1.0 + 5.0 * (i % 2), 2.0, 1.0, 0.5) for i in range(30)]

    config = t30.Config("x", Station(1, 0.5, "exponential"), (t30.Case("wait", "mean_wait", 1.0),))
    result = t30.run_config(config, runner)
    assert result["doublings"] == t30.MAX_DOUBLINGS
    assert result["stopped_at_cap"] is True
    assert result["passed"] is False


def test_r05_the_compute_branch_is_t3s() -> None:
    fast = t30.branch(3.2)
    assert fast["drop_lognormal_0.9"] is False
    assert fast["grid_scale"] == 1e5
    slow = t30.branch(20.0)
    assert slow["drop_lognormal_0.9"] is True
    assert slow["grid_scale"] == 2e4


def test_r06_the_guard_runs_first_and_a_refusal_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def refuse(test_id: str) -> str:
        calls.append(test_id)
        raise SystemExit(3)

    def runner(_station: Station, _horizon: float) -> list[Replication]:
        raise AssertionError("no run may start before the guard passes")

    monkeypatch.setattr("bindline.prereg.guard.require_frozen", refuse)
    with pytest.raises(SystemExit) as stop:
        t30.main(runner, tmp_path)
    assert stop.value.code == 3
    assert calls == ["T3"]
    assert not list(tmp_path.iterdir())
