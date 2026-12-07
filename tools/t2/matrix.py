"""T2's item exclusions and the error matrix (T2 lines 60-69), from one record per call.

Each record is one model's final call on one scored item, after any fault retries:
- `outcome` is how the call ended: "answer", "timeout" (the model was responding at the
  time-out, line 64) or "fault" (a transport, API or harness fault after 2 retries, line 60);
- `verdict` is the adjudicator's mark for an answer: "correct", "wrong" or "unparseable", or
  "cannot_run" when the item's adjudication cannot run (line 61). An empty answer is
  "unparseable" (line 67).

Exclusions are applied in the protocol's order and remove an item for **all** models (lines
59-61): first any item with a faulted call, then any item whose adjudication cannot run. Every
other call is scored: a time-out, a wrong, an empty or an unparseable answer is an error (lines
63-67). The result holds, per task family, the retained items in a fixed order, each model's
outcome on each ("correct", "wrong" or "unparseable"; a time-out counts as wrong for e, and is
counted separately), every removed item with its reason, and the per-model time-out and
unparseable counts (line 69). Nothing here calls a model or reads an item.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from tools.t2.analysis import Outcome
from tools.t2.items import FAMILIES

Ending = Literal["answer", "timeout", "fault"]
Verdict = Literal["correct", "wrong", "unparseable", "cannot_run"]


@dataclass(frozen=True)
class Record:
    family: str
    item: str
    model: str
    outcome: Ending
    verdict: Verdict | None = None  # None unless the call ended in an answer


@dataclass(frozen=True)
class FamilyMatrix:
    items: list[str]  # retained, sorted
    outcomes: dict[str, list[Outcome]]  # per model, in `items` order
    removed: dict[str, str]  # item -> "fault" or "adjudication cannot run"
    timeouts: dict[str, int]
    unparseable: dict[str, int]


def _check(record: Record) -> None:
    if record.family not in FAMILIES:
        raise ValueError(f"unknown task family {record.family!r}")
    if record.outcome not in ("answer", "timeout", "fault"):
        raise ValueError(f"unknown call outcome {record.outcome!r}")
    if (record.outcome == "answer") != (record.verdict is not None):
        raise ValueError(f"{record.item}/{record.model}: a verdict belongs to an answer only")
    if record.verdict not in (None, "correct", "wrong", "unparseable", "cannot_run"):
        raise ValueError(f"unknown verdict {record.verdict!r}")


Cells = dict[str, dict[str, Record]]  # item -> model -> record


def _index(records: Iterable[Record], models: list[str],
           expected: Mapping[str, Iterable[str]]) -> dict[str, Cells]:  # fmt: skip
    if set(expected) != set(FAMILIES):
        raise ValueError(f"the scored item IDs of every task family: {FAMILIES}")
    for family, given in expected.items():
        listed = list(given)
        if len(set(listed)) != len(listed):
            raise ValueError(f"{family}: a scored item ID listed twice")
    by: dict[str, Cells] = {f: {} for f in FAMILIES}
    for record in records:
        _check(record)
        if record.model not in models:
            raise ValueError(f"{record.model!r} is not a pinned model")
        cell = by[record.family].setdefault(record.item, {})
        if record.model in cell:
            raise ValueError(f"{record.item}/{record.model}: one record per call")
        cell[record.model] = record
    for family, items in by.items():
        wanted = set(expected[family])
        if set(items) != wanted:  # no scored item is dropped unlisted (lines 66, 69)
            missing, extra = sorted(wanted - set(items)), sorted(set(items) - wanted)
            raise ValueError(f"{family}: items without records {missing[:5]}, "
                             f"records for unlisted items {extra[:5]}")  # fmt: skip
        for item, cell in items.items():
            if sorted(cell) != models:
                raise ValueError(f"{family} {item}: a record for every model (line 60)")
    return by


def _removed(items: Cells, unadjudicable: Iterable[str]) -> dict[str, str]:
    """Exclusion 1 (a faulted call), then exclusion 2 (adjudication cannot run: the item's own
    check fails, or the adjudicator cannot run on an answer), lines 59-61."""
    own = set(unadjudicable)
    if not own <= set(items):
        stray = sorted(own - set(items))[:5]
        raise ValueError(f"unadjudicable items that are not scored: {stray}")
    removed = {i: "fault" for i, cell in items.items()
               if any(r.outcome == "fault" for r in cell.values())}  # fmt: skip
    cannot = {i for i, cell in items.items()
              if i in own or any(r.verdict == "cannot_run" for r in cell.values())}  # fmt: skip
    removed |= {i: "adjudication cannot run" for i in cannot if i not in removed}
    return dict(sorted(removed.items()))


def _score(record: Record) -> Outcome:
    """A time-out is an error (line 64), marked wrong for e and counted apart."""
    if record.outcome == "timeout" or record.verdict == "wrong":
        return "wrong"
    if record.verdict == "unparseable":
        return "unparseable"
    if record.verdict == "correct":
        return "correct"
    raise ValueError(f"{record.item}/{record.model}: no score for a removed call")


def build(records: Iterable[Record], models: Iterable[str],
          expected: Mapping[str, Iterable[str]],
          unadjudicable: Mapping[str, Iterable[str]] | None = None,
          ) -> dict[str, FamilyMatrix]:  # fmt: skip
    """The exclusions and the error matrix for both task families. `expected` holds each task
    family's scored item IDs: every one needs exactly one record per model, and no other item
    may appear. `unadjudicable` holds items whose own check fails (line 61), whatever the
    calls did. Time-out and unparseable counts cover the retained items only."""
    chosen = sorted(models)
    own = unadjudicable or {}
    if not set(own) <= set(FAMILIES):
        unknown = sorted(set(own) - set(FAMILIES))
        raise ValueError(f"unadjudicable items for an unknown task family: {unknown}")
    out: dict[str, FamilyMatrix] = {}
    for family, items in _index(records, chosen, expected).items():
        removed = _removed(items, own.get(family, ()))
        kept = sorted(i for i in items if i not in removed)
        out[family] = FamilyMatrix(
            kept,
            {m: [_score(items[i][m]) for i in kept] for m in chosen},
            removed,
            {m: sum(items[i][m].outcome == "timeout" for i in kept) for m in chosen},
            {m: sum(items[i][m].verdict == "unparseable" for i in kept) for m in chosen},
        )
    return out


def outcomes_by_family(matrices: Mapping[str, FamilyMatrix]) -> dict[str, dict[str, list[Outcome]]]:
    """The analysis input: per task family, in FAMILIES order, each model's outcomes."""
    return {f: matrices[f].outcomes for f in FAMILIES}
