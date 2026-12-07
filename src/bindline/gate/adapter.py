"""The gate's adapter onto the frozen M5 frontier (gate step 6; `docs/gate/design.md` G-8 items
18 and 23-29; ADR-0020).

`Adapter` implements item 18's `Frontier` for `bindline check`. For a pool of one task class it
takes that class's live LAB or FIELD card of the highest grade, newest on a tie (item 23), and
builds the frontier's pool:
- review time: the card's median and P90 verify minutes read as a lognormal, so the mean review
  time is median x exp(sigma^2 / 2) and its CV is sqrt(exp(sigma^2) - 1), with
  sigma = ln(P90 / median) / z_0.9 (item 24);
- acceptance: 1 - the card's rework-rate estimate (item 25);
- arrivals: the pool's agent volume per quarter over its working minutes, at
  `hours_per_fte_quarter` hours per FTE (item 26), so time is in working minutes;
- reviewers: c = max(1, floor(FTE)), the review time scaled by c / FTE to keep capacity, and no
  human-made work (item 27).

A pool of two or more task classes (item 28), or one whose class has no such card or a card
missing a number, cannot be placed: `UnplaceableError`, which the gate refuses (exit 30).
`validated` passes the `[limits]` table of `frontier.toml` in the rules folder to the frontier;
with no table every pool is outside (item 29). The gate itself still does no queueing arithmetic.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from bindline.cards.model import GRADE_ORDER, Card, Event, effective_expiry, effective_grade
from bindline.frontier import model
from bindline.gate.frontier import Pool, Region, UnplaceableError
from bindline.gate.registry import fired_for

Z90 = 1.2815515655446004  # the standard normal 90th percentile
LEVELS = ("LAB", "FIELD")


@dataclass(frozen=True)
class Service:
    mean: float  # minutes per review
    cv: float
    accept: float


def service(card: Card) -> Service | None:
    """Item 24 and 25's review time, CV and acceptance from one card; None if it lacks one."""
    m = card.metrics
    median, p90, rework = m.verify_minutes_median, m.verify_minutes_p90, m.rework_rate
    if not median or p90 is None or rework is None or rework.estimate >= 1:
        return None
    try:  # an extreme ratio overflows: the card cannot place a pool (Fable, deep dive)
        sigma = math.log(p90 / median) / Z90
        return Service(median * math.exp(sigma**2 / 2), math.sqrt(math.expm1(sigma**2)),
                       1 - rework.estimate)  # fmt: skip
    except OverflowError:
        return None


def chosen(
    cards: Mapping[str, Card], events: Mapping[Event, tuple[datetime, ...]], as_of: datetime
) -> dict[str, Card]:
    """Item 23: per task class, the live LAB or FIELD card of the highest grade, newest on a
    tie, then the lowest card id."""
    best: dict[str, Card] = {}
    for card in sorted(cards.values(), key=lambda c: c.card_id):
        live = card.measured_at <= as_of < effective_expiry(card, fired_for(card, events))
        if not live or effective_grade(card) not in LEVELS:
            continue
        rank = (GRADE_ORDER.index(effective_grade(card)), card.measured_at)
        held = best.get(card.task_class)
        if held is None or rank > (GRADE_ORDER.index(effective_grade(held)), held.measured_at):
            best[card.task_class] = card
    return best


@dataclass(frozen=True)
class Adapter:
    cards: Mapping[str, Card]  # item 23's choice, by task class
    hours_per_fte_quarter: Decimal
    limits: Mapping[str, float] | None = None

    def pool(self, pool: Pool) -> model.Pool:
        if len(pool.task_classes) != 1:
            raise UnplaceableError(f"task classes {', '.join(pool.task_classes)} cannot be "
                                   "combined (G-8 item 28)")  # fmt: skip
        task = pool.task_classes[0]
        card = self.cards.get(task)
        if card is None:
            raise UnplaceableError(f"no live LAB or FIELD card of task class {task} (item 23)")
        svc = service(card)
        if svc is None:
            lacks = "verify_minutes_median, verify_minutes_p90 or a rework_rate below 1"
            raise UnplaceableError(f"card {card.card_id} lacks {lacks} (items 24-25)")
        fte = float(pool.fte)
        c = max(1, math.floor(fte))
        minutes = float(self.hours_per_fte_quarter) * 60  # one quarter of working time
        try:  # an input the frontier refuses is a refusal, never a traceback (Fable m-1, #111)
            return model.Pool(c=c, s=svc.mean * c / fte, cv=svc.cv, lam_h=0.0, p_h=1.0,
                              lam_a=float(pool.volume) / minutes, p_a=svc.accept)  # fmt: skip
        except model.InputError as exc:
            raise UnplaceableError(f"the frontier refuses the pool's inputs: {exc}") from None

    def region(self, pool: Pool) -> Region:
        answer = model.region(self.pool(pool))
        return Region(answer.falling, Decimal(repr(answer.distance)))

    def validated(self, pool: Pool) -> bool:
        return model.validated(self.pool(pool), self.limits)
