"""Tests for src/bindline/frontier, IDs FR-01..FR-10 (`docs/frontier/design.md`, F-1 to F-7).

Only the frontier's own arithmetic against closed forms: no simulator, no data, no simulator
output (CONTRIBUTING, Seal rule). No T5 computation.
"""

import ast
import math
from pathlib import Path

import pytest

from bindline.frontier.model import (
    InputError,
    Pool,
    erlang_c,
    mean_wait,
    p90_wait,
    region,
    throughput,
    utilization,
    validated,
)
from bindline.frontier.spike import Spike, spike_p90, spike_region, spike_throughput

T3_SPIKE = Spike(amplitude=2, duty=0.1, period=200)


def pool(rho: float, c: int = 5, cv: float = 1.0, p: float = 0.9) -> Pool:
    """A single-kind pool at utilization rho with mean review time 1."""
    return Pool(c=c, s=1.0, cv=cv, lam_h=rho * c * p, p_h=p)


def test_fr01_erlang_c_matches_known_values() -> None:
    assert erlang_c(2, 1.0) == pytest.approx(1 / 3)
    assert erlang_c(1, 0.7) == pytest.approx(0.7)
    assert erlang_c(2, 1.6) == pytest.approx(0.7111, abs=1e-4)
    assert erlang_c(5, 4.5) == pytest.approx(0.7625, abs=1e-4)
    assert 0 < erlang_c(2000, 1990.0) < 1  # the recursion is stable for large c


@pytest.mark.parametrize("cv", [0.0, 1.0, 2.0])
def test_fr02_one_reviewer_gives_pollaczek_khinchine_and_the_exact_mm1_tail(cv: float) -> None:
    rho = 0.7
    one = pool(rho, c=1, cv=cv, p=1.0)
    assert mean_wait(one) == pytest.approx(rho * (1 + cv**2) / (2 * (1 - rho)))
    exact = pool(rho, c=1, p=1.0)
    assert p90_wait(exact) == pytest.approx(math.log(rho / 0.1) / (1 - rho))


def test_fr03_p90_is_zero_below_ten_percent_waiting_and_infinite_at_capacity() -> None:
    assert p90_wait(pool(0.3, c=21)) == 0.0
    assert math.isinf(p90_wait(pool(1.0)))
    assert math.isinf(mean_wait(pool(1.2)))


def test_fr04_throughput_meets_at_capacity_and_falls_past_it_only_for_weaker_agents() -> None:
    assert throughput(pool(0.9999)) == pytest.approx(throughput(pool(1.0)), rel=1e-3)
    assert throughput(pool(1.5)) == pytest.approx(0.9 * 5)  # one kind: p * c / s
    mixed = Pool(c=1, s=1, cv=1, lam_h=1, p_h=0.9, lam_a=1, p_a=0.5)
    assert throughput(mixed) == pytest.approx(0.6802, abs=1e-4)  # Fable's PR-73 check

    def at(lam_a: float, p_a: float) -> float:
        return throughput(Pool(c=4, s=1, cv=1, lam_h=3, p_h=0.9, lam_a=lam_a, p_a=p_a))

    falling = [at(x, 0.5) for x in (0.5, 1.0, 2.0, 4.0)]
    rising = [at(x, 0.95) for x in (0.5, 1.0, 2.0, 4.0)]
    assert falling[1] > falling[2] > falling[3]  # past capacity
    assert rising == sorted(rising)


def test_fr05_the_falling_region_is_at_or_past_capacity() -> None:
    assert region(pool(1.0)).falling
    assert region(pool(1.3)).falling
    assert region(pool(1.3)).distance == pytest.approx(0.3)
    near = region(pool(0.96))
    assert not near.falling
    assert near.distance == pytest.approx(0.04)


def test_fr06_metamorphic_doubling_and_time_units() -> None:
    small = Pool(c=3, s=1, cv=2, lam_h=1.2, p_h=0.9, lam_a=0.6, p_a=0.6)
    double = Pool(c=6, s=1, cv=2, lam_h=2.4, p_h=0.9, lam_a=1.2, p_a=0.6)
    assert utilization(double) == pytest.approx(utilization(small))
    slow = Pool(c=3, s=10, cv=2, lam_h=0.12, p_h=0.9, lam_a=0.06, p_a=0.6)
    assert utilization(slow) == pytest.approx(utilization(small))
    assert p90_wait(slow) == pytest.approx(10 * p90_wait(small))


def test_fr07_spikes() -> None:
    base = pool(0.8)
    assert spike_throughput(base, T3_SPIKE) == pytest.approx(1.1 * base.lam_h)
    assert spike_p90(base, T3_SPIKE) > p90_wait(base)
    flat = Pool(c=3, s=1.0, cv=2.0, lam_h=2.0, p_h=0.8)  # C > 0.1, so not 0 against 0
    assert spike_p90(flat, Spike(1, 0.3, 100)) == pytest.approx(p90_wait(flat))
    fluid = Pool(c=5, s=1.0, cv=1.0, lam_h=0.5, p_h=1.0)  # closed form 8.1526 (Fable, PR-74)
    assert spike_p90(fluid, Spike(20, 0.05, 200)) == pytest.approx(8.153, abs=5e-3)
    mixed = Pool(c=2, s=1.0, cv=2.0, lam_h=1.0, p_h=0.8)  # root of the two-phase mixture
    assert spike_p90(mixed, Spike(1.4, 0.2, 50)) == pytest.approx(9.6757, abs=1e-3)
    assert spike_p90(pool(0.5), T3_SPIKE) == pytest.approx(p90_wait(pool(0.5)))  # the weak cell
    assert spike_p90(base, Spike(2, 0.1, 400)) > spike_p90(base, T3_SPIKE)  # a longer period
    assert math.isinf(spike_p90(pool(0.95), T3_SPIKE))
    assert spike_p90(pool(0.3, c=21), Spike(1.2, 0.1, 200)) == 0.0  # fewer than 10% wait
    assert spike_region(pool(0.95), T3_SPIKE).falling


def test_fr08_validated_needs_the_t3_limits_and_t3_conditions() -> None:
    limits = {"exponential": 0.85, "lognormal": 0.8}
    assert validated(pool(0.8), limits)
    assert validated(pool(0.85), limits)  # rho = u_v is inside
    assert not validated(pool(0.8), None)
    assert not validated(pool(0.9), limits)
    assert not validated(pool(0.8, p=0.8), limits)
    assert not validated(pool(0.8, c=35), limits)
    assert not validated(pool(0.8, cv=1.5), limits)
    assert validated(pool(0.7, cv=2.0), limits)


@pytest.mark.parametrize("bad", [{"c": 0}, {"c": True}, {"s": 0.0}, {"cv": -1.0}, {"p_h": 0.0},
                                 {"p_a": 1.5}, {"lam_h": math.nan}])  # fmt: skip
def test_fr09_out_of_range_inputs_are_refused(bad: dict[str, object]) -> None:
    args: dict[str, object] = {"c": 2, "s": 1.0, "cv": 1.0, "lam_h": 1.0, "p_h": 0.9} | bad
    with pytest.raises(InputError):
        Pool(**args)  # type: ignore[arg-type]
    for spike in ((0.5, 0.1, 1.0), (2.0, 0.0, 1.0), (2.0, 1.0, 1.0), (2.0, 0.1, 0.0)):
        with pytest.raises(InputError):
            Spike(*spike)


def test_fr10_the_module_imports_the_standard_library_only_and_never_the_gate() -> None:
    allowed = {"math", "collections.abc", "dataclasses", "typing",
               "bindline.frontier", "bindline.frontier.model"}  # fmt: skip
    folder = Path(__file__).resolve().parents[2] / "src" / "bindline" / "frontier"
    for path in folder.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert names <= allowed, (path.name, names - allowed)
