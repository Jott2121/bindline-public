"""Tests for tools/t3/closed.py and tools/t3/oracle.py, IDs O-01..O-07 (prereg T3, Data).

Short development runs only, seeds 900-905 (T3's scored seeds are 0-29, 100-129 and 200-229).
The oracle never imports the frontier, and the closed forms are computed apart from it.
"""

import ast
import math
from pathlib import Path

import pytest
from tools.t3 import closed
from tools.t3.oracle import LOG_MU, LOG_SIGMA, Station, _service, replicate

HERE = Path(__file__).resolve().parents[2] / "tools" / "t3"


def test_o01_closed_forms_match_known_values() -> None:
    assert closed.erlang_c(1, 0.7) == pytest.approx(0.7)
    assert closed.erlang_c(2, 1.0) == pytest.approx(1 / 3)
    assert closed.mmc_mean_wait(1, 0.9) == pytest.approx(9.0)
    assert closed.mg1_mean_wait(0.5, 1.0, 1.0) == pytest.approx(1.0)  # M/M/1 at 0.5
    assert closed.mg1_mean_wait(0.5, 1.0, 0.0) == pytest.approx(0.5)  # M/D/1 is half
    number, time = closed.jackson_rework(1, 0.5, 0.0)
    assert number == pytest.approx(1.0)  # M/M/1 L at rho 0.5
    assert time == pytest.approx(2.0)  # Little: L / lam


def test_o02_lognormal_has_mean_one_and_cv_two() -> None:
    mean = math.exp(LOG_MU + LOG_SIGMA**2 / 2)
    sd = mean * math.sqrt(math.exp(LOG_SIGMA**2) - 1)
    assert mean == pytest.approx(1.0)
    assert sd == pytest.approx(2.0)
    service = _service("lognormal")  # the Ciw object itself (Fable, PR-75)
    assert service.mean == pytest.approx(1.0)
    assert service.variance == pytest.approx(4.0)


def test_o03_a_replication_is_reproducible_from_its_seed() -> None:
    station = Station(c=2, lam=1.2, service="exponential")
    assert replicate(station, 900, 2000.0) == replicate(station, 900, 2000.0)
    assert replicate(station, 900, 2000.0) != replicate(station, 901, 2000.0)


def test_o04_warm_up_drops_the_first_tenth() -> None:
    rep = replicate(Station(c=1, lam=0.5, service="exponential"), 902, 20000.0)
    assert rep.arrival_rate == pytest.approx(0.5, rel=0.05)
    assert rep.measured == pytest.approx(0.5 * 18000, rel=0.05)


def test_o05_a_short_run_agrees_with_the_closed_forms_roughly() -> None:
    rep = replicate(Station(c=2, lam=1.0, service="exponential"), 903, 40000.0)
    assert rep.p_wait == pytest.approx(closed.erlang_c(2, 1.0), abs=0.03)
    assert rep.mean_wait == pytest.approx(closed.mmc_mean_wait(2, 1.0), rel=0.15)
    assert rep.mean_number == pytest.approx(rep.arrival_rate * rep.mean_time, rel=0.05)


def test_o06_rework_adds_time_in_the_system_not_wait_to_the_first_review() -> None:
    plain = replicate(Station(c=1, lam=0.4, service="exponential"), 904, 20000.0)
    looped = replicate(Station(c=1, lam=0.4, service="exponential", rework=0.3), 904, 20000.0)
    assert looped.mean_time > plain.mean_time
    _, time = closed.jackson_rework(1, 0.4, 0.3)
    assert looped.mean_time == pytest.approx(time, rel=0.15)
    assert looped.mean_wait == pytest.approx(closed.mmc_mean_wait(1, 0.4 / 0.7), rel=0.15)
    with pytest.raises(ValueError, match="unknown service"):
        replicate(Station(c=1, lam=0.4, service="weibull"), 905, 10.0)


def test_o07_neither_module_imports_the_frontier() -> None:
    for path in (HERE / n for n in ("oracle.py", "closed.py", "t30.py")):  # grid.py scores T3(1)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any(name.startswith("bindline.frontier") for name in names), path.name
