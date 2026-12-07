"""The Ciw 3.2.7 oracle for T3 (prereg T3, Data; decision D-04).

One FIFO station of `c` servers fed by Poisson arrivals, with a finished item returning to its
queue with probability `rework`. `replicate` runs one replication by time with
`simulate_until_max_time` and measures what T3 needs:
- warm-up drops customers whose first arrival is in the first 10% of the horizon;
- a measured customer who has not started its first review at the end is left out and counted;
- a customer's wait is its first record's wait (T3, Definitions); rework adds time in the
  system, not wait;
- for the T3(1) grid, the P90 wait is the 90th percentile of the started measured customers'
  waits (COMMON §2: numpy's `linear` method), and throughput is the customers who leave accepted
  in the measured horizon per unit of measured time (T3, Definitions);
- a periodic spike doubles the arrival rate for the first 10% of every 200 time units (T3,
  Periodic spike), through Ciw's `PoissonIntervals`, built after the seed is set.

Time is in mean service times. No frontier import (T3, Order of work, step 1).
"""

import math
import warnings
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import ciw
import numpy as np

WARM_UP = 0.1
LOG_MU, LOG_SIGMA = -math.log(5) / 2, math.sqrt(math.log(5))  # lognormal, mean 1 and CV 2
AMPLITUDE, DUTY, PERIOD = 2.0, 0.1, 200.0  # T3, Periodic spike


@dataclass(frozen=True)
class Station:
    c: int
    lam: float  # external arrival rate
    service: str  # "exponential", "deterministic" or "lognormal", mean 1
    rework: float = 0.0  # probability a finished item returns to the queue
    spike: bool = False  # the periodic spike (T3(1) grid only)


@dataclass(frozen=True)
class Replication:
    measured: int  # customers whose first arrival is in the measured horizon
    unstarted: int  # of those, not started their first review at the end
    p_wait: float  # share of started measured customers who waited
    mean_wait: float  # mean first wait of started measured customers
    mean_time: float  # mean time in the system of measured customers who left
    mean_number: float  # time-average number in the system over the measured horizon
    arrival_rate: float  # measured arrivals / measured time
    p90_wait: float = math.nan  # 90th percentile of the started measured customers' first waits
    throughput: float = math.nan  # accepted exits in the measured horizon / measured time


def _service(kind: str) -> Any:
    if kind == "exponential":
        return ciw.dists.Exponential(rate=1.0)
    if kind == "deterministic":
        return ciw.dists.Deterministic(value=1.0)
    if kind == "lognormal":
        return ciw.dists.Lognormal(mean=LOG_MU, sd=LOG_SIGMA)
    raise ValueError(f"unknown service {kind!r}")


def _arrivals(station: Station, horizon: float) -> Any:
    if not station.spike:
        return ciw.dists.Exponential(rate=station.lam)
    if not math.isfinite(horizon):  # Ciw would draw spike dates forever (Fable m-3 on #107)
        raise ValueError("a spike needs a finite horizon")
    rates = [AMPLITUDE * station.lam, station.lam]
    return ciw.dists.PoissonIntervals(rates, [DUTY * PERIOD, PERIOD], horizon)


def network(station: Station, horizon: float = math.inf) -> Any:
    """Ciw's network; a spike's arrival dates are drawn here, so call it after `ciw.seed`."""
    return ciw.create_network(
        arrival_distributions=[_arrivals(station, horizon)],
        service_distributions=[_service(station.service)],
        number_of_servers=[station.c],
        routing=[[float(station.rework)]],  # Ciw needs a float probability
    )


def replicate(station: Station, seed: int, horizon: float) -> Replication:
    """One replication of `horizon` time units with Ciw seed `seed`."""
    ciw.seed(seed)
    with warnings.catch_warnings():  # Ciw deep-copies the spike's itertools.cycle (Python 3.12)
        warnings.filterwarnings("ignore", "Pickle, copy, and deepcopy", DeprecationWarning)
        sim = ciw.Simulation(network(station, horizon))
    sim.simulate_until_max_time(horizon)
    start = WARM_UP * horizon
    visits: dict[int, list[Any]] = defaultdict(list)
    for record in sim.get_all_records():
        visits[record.id_number].append(record)
    first: dict[int, float] = {}  # first arrival
    wait: dict[int, float | None] = {}  # first wait; None if the first review never started
    left: dict[int, float] = {}  # exit time, for customers who left
    for key, recs in visits.items():
        recs.sort(key=lambda r: r.arrival_date)
        first[key], wait[key] = recs[0].arrival_date, recs[0].waiting_time
        if recs[-1].destination == -1:
            left[key] = recs[-1].exit_date
    for node in sim.nodes[1:-1]:
        for ind in node.all_individuals:
            if ind.id_number not in first:  # no visit finished yet
                first[ind.id_number] = ind.arrival_date
                started = bool(ind.server)
                wait[ind.id_number] = ind.service_start_date - ind.arrival_date if started else None
    measured = [k for k, t in first.items() if t >= start]
    started_waits = [w for k in measured if (w := wait[k]) is not None]
    times = [left[k] - first[k] for k in measured if k in left]
    span = horizon - start
    accepted = sum(start <= t <= horizon for t in left.values())
    presence = sum(
        max(0.0, min(left.get(k, horizon), horizon) - max(t, start)) for k, t in first.items()
    )
    return Replication(
        measured=len(measured),
        unstarted=len(measured) - len(started_waits),
        p_wait=sum(w > 0 for w in started_waits) / len(started_waits),
        mean_wait=sum(started_waits) / len(started_waits),
        mean_time=sum(times) / len(times),
        mean_number=presence / span,
        arrival_rate=len(measured) / span,
        p90_wait=float(np.percentile(started_waits, 90, method="linear")),
        throughput=accepted / span,
    )
