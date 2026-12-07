"""The frontier interface G-04 and G-08 read (`docs/gate/design.md`, G-3; G-8 items 14, 18, 19).

A **pool** is every plan row with one `reviewer_pool` code in one quarter, its reviewer FTE and
agent volume summed over those rows. The gate asks a frontier two things about a pool:
`region(pool)`, whether its operating point is in the falling region and how far it is from the
boundary in utilization, and `validated(pool)`, whether it is inside the region T3 validated.
The gate compares the answers with its parameters and does no queueing arithmetic itself.

`Stub` answers from a fixed table set by each test and reads no frontier output (the seal rule,
before stage 5). `bindline check` uses `adapter.Adapter` on the frozen frontier (ADR-0020).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import NamedTuple, Protocol

from bindline.gate.plan import Plan, Row


@dataclass(frozen=True)
class Pool:
    code: str
    quarter: str
    fte: Decimal
    volume: Decimal
    task_classes: tuple[str, ...]


class Region(NamedTuple):
    falling: bool
    distance: Decimal  # from the falling-region boundary, in utilization, never negative


class UnplaceableError(ValueError):
    """The frontier cannot place a pool, such as one of task classes it cannot combine (item 18)."""


class Frontier(Protocol):
    def region(self, pool: Pool) -> Region: ...

    def validated(self, pool: Pool) -> bool: ...


@dataclass(frozen=True)
class Stub:
    """A frontier for tests: answers from `regions` by pool code, and `validated` by membership."""

    regions: Mapping[str, Region]
    validated_codes: frozenset[str] = field(default_factory=frozenset)

    def region(self, pool: Pool) -> Region:
        if pool.code not in self.regions:
            raise UnplaceableError(f"no stub region for pool {pool.code}")
        return self.regions[pool.code]

    def validated(self, pool: Pool) -> bool:
        return pool.code in self.validated_codes


def pool_rows(plan: Plan) -> dict[tuple[str, str], list[Row]]:
    """The rows of every pool by (code, quarter): every row naming the code in the quarter."""
    out: dict[tuple[str, str], list[Row]] = {}
    for row in plan.rows:
        if row.reviewer_pool:
            out.setdefault((row.reviewer_pool, row.quarter), []).append(row)
    return out


def pool_of(code: str, quarter: str, rows: Iterable[Row], task_map: Mapping[str, str]) -> Pool:
    """One pool from its rows, each counted once: the sums and the sorted task classes."""
    parts = [
        (r.planned_reviewer_fte or Decimal(0), r.agent_volume or Decimal(0), task_map[r.key[2]])
        for r in rows
    ]
    return Pool(
        code,
        quarter,
        sum((p[0] for p in parts), Decimal(0)),
        sum((p[1] for p in parts), Decimal(0)),
        tuple(sorted({p[2] for p in parts})),
    )


def pools(plan: Plan, task_map: Mapping[str, str]) -> dict[tuple[str, str], Pool]:
    """Every pool of the plan by (code, quarter) (G-8 item 14)."""
    return {
        key: pool_of(key[0], key[1], rows, task_map)
        for key, rows in sorted(pool_rows(plan).items())
    }
