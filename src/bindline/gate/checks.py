"""The gate's checks G-01 to G-12 (design G-3; G-04, G-08 and G-06's G-04 half per G-8 14-22).

`evaluate` applies every rule to a parsed plan and returns its findings, each citing exactly what
G-3 says it cites. Before any check runs, `cross_check` refuses a plan whose card ids or work
streams the registry and the task-class map do not know, or whose reviewed claim names no pool
(G-1). G-04 and G-08 ask `ctx.frontier`, which `bindline check` sets to the frozen frontier's
adapter (gate step 6); with none, a rule using them is refused, never skipped.
"""

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_CEILING, Decimal
from typing import NamedTuple

from bindline.cards.model import GRADE_ORDER, Card, Event, effective_expiry, effective_grade
from bindline.gate.frontier import (
    Frontier,
    Pool,
    Region,
    UnplaceableError,
    pool_of,
    pool_rows,
    pools,
)
from bindline.gate.plan import NEEDS_DEMAND_BASIS, Plan, Row
from bindline.gate.registry import InputRefused, Problem, Rule, fired_for

DEFAULTS = {
    "load_bearing_share": Decimal("0.05"),
    "min_cell": 10,
    "band": Decimal("0.05"),
    "max_unevidenced_share": Decimal("0.10"),
}  # G-8; the last is F-1's
SUPPORTS_LEVELS = ("LAB", "FIELD")  # FIELD-OSS supports shapes only; every claim is a level


@dataclass(frozen=True)
class Finding:
    severity: str
    rule: Rule
    rows: tuple[Row, ...]
    cards: tuple[str, ...]
    reason: str
    to_clear: str
    place: tuple[str, str]  # bu and quarter: the hit's own, else of the first cited row
    pool: str = ""  # the pool an unchecked-pool line names (G-8 item 21)

    @classmethod
    def of(cls, rule: Rule, hit: "Hit") -> "Finding":
        named = hit.place != ("", "") or not hit.rows  # G-11 names its line's BU (#251 m-4)
        place = hit.place if named else (hit.rows[0].key[0], hit.rows[0].quarter)
        severity = hit.severity or rule.severity  # G-04's band and unchecked pools are FLAGs
        return cls(severity, rule, hit.rows, hit.cards, hit.reason, hit.to_clear, place, hit.pool)


@dataclass(frozen=True)
class Context:
    plan: Plan
    cards: Mapping[str, Card]
    events: Mapping[Event, tuple[datetime, ...]]
    task_map: Mapping[str, str]
    as_of: datetime
    reviewed: frozenset[str] = frozenset()  # the map's reviewed_by_people (G-8 item 16)
    frontier: Frontier | None = None  # bindline check passes the adapter (gate step 6)


class Hit(NamedTuple):
    rows: tuple[Row, ...]
    cards: tuple[str, ...]
    reason: str
    to_clear: str
    place: tuple[str, str] = ("", "")  # bu and quarter, for a finding that cites no row
    severity: str = ""  # set only where G-3 fixes it whatever the rule's severity
    pool: str = ""  # the pool an unchecked-pool line names (G-8 item 21)


def cross_check(
    plan: Plan,
    cards: Mapping[str, Card],
    task_map: Mapping[str, str],
    reviewed: frozenset[str] = frozenset(),
) -> None:
    """Refusals that need the registry or the map: unknown card ids, unmapped work streams, and
    a reviewed claim whose `saved_in` cell row carries no pool (G-8 item 16)."""
    out = [
        Problem("plan", f"line {row.line}", f"unknown card id {card}")
        for row in plan.rows
        for card in (*row.card_ids, *([row.demand_basis] if row.demand_basis else []))
        if card not in cards
    ]
    out += [
        Problem("plan", f"line {row.line}", f"work stream {row.key[2]!r} is not in the map")
        for row in plan.rows
        if row.row_type == "cell" and row.key[2] not in task_map
    ]
    cell = {(r.key, r.quarter): r for r in plan.rows if r.row_type == "cell"}
    out += [
        Problem("plan", f"line {row.line}", f"reviewed work stream {row.saved_in[2]!r}: its "
                f"saved_in cell row carries no pool")
        for row in plan.rows
        if row.is_claim and row.saved_in[2] in reviewed
        and not cell[row.saved_in, row.quarter].reviewer_pool
    ]  # fmt: skip
    if out:
        raise InputRefused(out)


def _supporting(ctx: Context, row: Row) -> list[Card]:
    task = ctx.task_map.get(row.saved_in[2])
    cards = (ctx.cards[c] for c in row.card_ids)
    return [c for c in cards if c.task_class == task and c.measured_at <= ctx.as_of]


def _expiry(ctx: Context, card: Card) -> datetime:
    return effective_expiry(card, fired_for(card, ctx.events))


def live_grades(ctx: Context, row: Row) -> list[str]:
    """The effective grades of a claim's live supporting cards (G-2)."""
    return [effective_grade(c) for c in _supporting(ctx, row) if _expiry(ctx, c) > ctx.as_of]


def live_support(ctx: Context, row: Row) -> list[Card]:
    """A claim's live supporting cards graded LAB or FIELD: what supports it (G-2, G-4)."""
    return [c for c in _supporting(ctx, row)
            if _expiry(ctx, c) > ctx.as_of and effective_grade(c) in SUPPORTS_LEVELS]  # fmt: skip


def _g02_blocks(
    ctx: Context, stream: str, ids: Sequence[str], amount: Decimal, floor: Decimal
) -> bool:
    """G-02's verdict on a claim of `amount` in `stream` citing `ids`; `floor` is load-bearing."""
    task = ctx.task_map[stream]
    live = [c for c in (ctx.cards[i] for i in ids) if c.task_class == task
            and c.measured_at <= ctx.as_of < _expiry(ctx, c)]  # fmt: skip
    return amount >= floor and not any(effective_grade(c) in SUPPORTS_LEVELS for c in live)


def _share(params: Mapping[str, object]) -> Decimal:
    """The rule's `load_bearing_share`, or G-8's default."""
    return Decimal(str(params.get("load_bearing_share", DEFAULTS["load_bearing_share"])))


def _bu_lines(plan: Plan) -> dict[tuple[str, str], Decimal]:
    lines: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for row in plan.rows:
        if row.is_claim:
            lines[row.saved_in[0], row.quarter] += row.claimed_saving
    return lines


def not_expired(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    return [
        Hit((row,), (card.card_id,), f"card expired {_expiry(ctx, card):%Y-%m-%dT%H:%M:%SZ}",
         f"re-measure {card.task_class} or cite a live card")
        for row in ctx.plan.rows if row.is_claim
        for card in _supporting(ctx, row) if _expiry(ctx, card) <= ctx.as_of
    ]  # fmt: skip


def grade_supports(ctx: Context, params: Mapping[str, object]) -> list[Hit]:
    share = _share(params)
    lines, hits = _bu_lines(ctx.plan), list[Hit]()
    for row in (r for r in ctx.plan.rows if r.is_claim):
        floor = share * lines[row.saved_in[0], row.quarter]
        if _g02_blocks(ctx, row.saved_in[2], row.card_ids, row.claimed_saving, floor):
            grades = live_grades(ctx, row)  # one verdict for G-02 and G-06 (Fable m2 on #80)
            best = max(grades, key=GRADE_ORDER.index) if grades else "none"
            task = ctx.task_map[row.saved_in[2]]
            hits.append(Hit((row,), row.card_ids, f"load-bearing claim; best live grade {best}",
                         f"attach a live LAB or FIELD card of task class {task}"))  # fmt: skip
    return hits


def single_claim(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    groups: dict[tuple[tuple[str, ...], str], list[Row]] = defaultdict(list)
    for row in (r for r in ctx.plan.rows if r.is_claim):
        groups[row.saved_in, row.quarter].append(row)
    return [
        Hit(tuple(sorted(rows, key=lambda r: (r.key, r.quarter))), (),
         f"{len(rows)} claims on cell {'/'.join(key[0])} {key[1]}",
         "keep one claim on this cell")
        for key, rows in groups.items() if len(rows) > 1
    ]  # fmt: skip


def conserves(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    rows, hits = ctx.plan.rows, list[Hit]()
    totals = {(r.key[0], r.quarter): r for r in rows if r.row_type == "bu_total"}
    lines = _bu_lines(ctx.plan)
    cells = {(r.key[0], r.quarter) for r in rows if r.row_type == "cell"} | set(lines)
    for bu, quarter in sorted(cells | set(totals)):
        total = totals.get((bu, quarter))
        mine = [r for r in rows if r.row_type == "cell" and (r.key[0], r.quarter) == (bu, quarter)]
        sums = (
            sum(r.headcount for r in mine),
            sum((r.baseline for r in mine), Decimal(0)),
            lines.get((bu, quarter), Decimal(0)),
        )
        if total is None:
            reason, fix = f"no bu_total row for {bu} {quarter}", "add the bu_total row"
            hits.append(Hit((), (), reason, fix, (bu, quarter)))
        elif sums != (total.headcount, total.baseline, total.claimed_saving):
            reason = f"cells sum to headcount {sums[0]}, baseline {sums[1]}, claims {sums[2]}"
            hits.append(Hit((total,), (), reason, "make the cells add up to the BU total"))
    return hits


def cell_size_at_least(ctx: Context, params: Mapping[str, object]) -> list[Hit]:
    floor = int(str(params.get("min_cell", DEFAULTS["min_cell"])))
    cell = {(r.key, r.quarter): r for r in ctx.plan.rows if r.row_type == "cell"}
    hits: list[Hit] = []
    for row in (r for r in ctx.plan.rows if r.is_claim):
        target = cell[row.saved_in, row.quarter]
        if target.headcount < floor:
            rows: tuple[Row, ...] = (row,) if target is row else (row, target)
            name = "/".join(target.key)
            hits.append(Hit(rows, (), f"cell {name} of {target.headcount} people is below {floor}",
                         f"claim on a cell of at least {floor} people"))  # fmt: skip
    return hits


def _frontier(ctx: Context) -> Frontier:
    assert ctx.frontier is not None  # noqa: S101 - evaluate refuses G-04 and G-08 without one
    return ctx.frontier


def _unplaceable(pool: Pool, rows: Sequence[Row], exc: UnplaceableError) -> InputRefused:
    """A pool the frontier cannot place is refused, never a verdict (G-8 item 18)."""
    name = f"merged pool {pool.code} (G-06, G-8 item 19)" if "+" in pool.code else \
        f"reviewer_pool {pool.code}"  # fmt: skip
    return InputRefused([Problem("plan", f"line {r.line}", f"{name}: {exc}") for r in rows])


def _region(ctx: Context, pool: Pool, rows: Sequence[Row]) -> Region:
    try:
        return _frontier(ctx).region(pool)
    except UnplaceableError as exc:
        raise _unplaceable(pool, rows, exc) from None


def _validated(ctx: Context, pool: Pool, rows: Sequence[Row]) -> bool:
    try:
        return _frontier(ctx).validated(pool)
    except UnplaceableError as exc:
        raise _unplaceable(pool, rows, exc) from None


def _claim_pools(ctx: Context) -> list[tuple[Row, Pool, list[Row]]]:
    """Each claim whose `saved_in` cell row carries a pool, with that pool and its rows."""
    cell = {(r.key, r.quarter): r for r in ctx.plan.rows if r.row_type == "cell"}
    rows = pool_rows(ctx.plan)
    out = []
    for row in (r for r in ctx.plan.rows if r.is_claim):
        key = (cell[row.saved_in, row.quarter].reviewer_pool, row.quarter)
        if key[0]:
            out.append((row, pool_of(*key, rows[key], ctx.task_map), rows[key]))
    return out


def _named(pool: Pool) -> str:
    return f"pool {pool.code} {pool.quarter}: FTE {pool.fte}, volume {pool.volume}"


def _falling(ctx: Context, pool: Pool, rows: Sequence[Row]) -> bool:
    if pool.volume == 0:  # outside the falling region and not near it (G-8 item 18)
        return False
    return _region(ctx, pool, rows).falling


def queue_region(ctx: Context, params: Mapping[str, object]) -> list[Hit]:
    """G-04 (G-8 items 15, 17, 20, 21): the claim row only, the pool in `reason`. Every pool the
    frontier cannot place is named in one refusal (Fable m1 on #98)."""
    band = Decimal(str(params.get("band", DEFAULTS["band"])))
    hits: list[Hit] = []
    problems: list[Problem] = []
    carried = set()
    for row, pool, rows in _claim_pools(ctx):
        carried.add((pool.code, pool.quarter))
        fix = f"add reviewer FTE to pool {pool.code} or cut the volume it reviews"
        if pool.volume == 0:  # outside the falling region and not near it (G-8 item 18)
            continue
        try:
            region = _region(ctx, pool, rows)
        except InputRefused as refused:
            problems += refused.problems
            continue
        if region.falling:
            hits.append(Hit((row,), (), f"{_named(pool)} is in the falling region", fix))
        elif region.distance <= band:
            hits.append(Hit((row,), (), f"{_named(pool)} is within {band} of the falling region",
                            fix, severity="FLAG"))  # fmt: skip
    members = pool_rows(ctx.plan)
    for key, pool in pools(ctx.plan, ctx.task_map).items():
        if key in carried:
            continue
        try:
            falling = _falling(ctx, pool, members[key])
        except InputRefused as refused:
            problems += refused.problems
            continue
        if falling:
            fix = f"name pool {pool.code} on a claim's saved_in cell row, or drop its rows' " \
                  "pool columns"  # fmt: skip
            reason = f"unchecked pool {pool.code}: {_named(pool)} is in the falling region"
            hits.append(Hit((), (), reason, fix, ("*", pool.quarter), "FLAG", pool.code))
    if problems:
        raise InputRefused(problems)
    return hits


def inside_validated_region(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    """G-08 (G-8 items 15, 20): claim-carried pools only; unchecked pools are not looked at."""
    hits: list[Hit] = []
    problems: list[Problem] = []
    for row, pool, rows in _claim_pools(ctx):
        try:
            inside = _validated(ctx, pool, rows)
        except InputRefused as refused:
            problems += refused.problems
            continue
        if not inside:
            fix = f"keep pool {pool.code} inside the validated region, or measure it"
            hits.append(Hit((row,), (), f"{_named(pool)} is outside the region T3 validated", fix))
    if problems:
        raise InputRefused(problems)
    return hits


def _g04_flips(ctx: Context, rows: Sequence[Row], quarter: str) -> bool:
    """G-06's G-04 half (G-8 items 19, 22): does merging these claims' pools flip G-04?"""
    cell = {(r.key, r.quarter): r for r in ctx.plan.rows if r.row_type == "cell"}
    codes = {cell[r.saved_in, quarter].reviewer_pool for r in rows}
    if "" in codes or len(codes) <= 1:  # a mixed merge, no pool, or one shared pool: no flip
        return False
    members = pool_rows(ctx.plan)
    parts = any(_falling(ctx, pool_of(c, quarter, members[c, quarter], ctx.task_map),
                         members[c, quarter]) for c in sorted(codes))  # fmt: skip
    union = [r for c in sorted(codes) for r in members[c, quarter]]
    merged = pool_of("+".join(sorted(codes)), quarter, union, ctx.task_map)
    return _falling(ctx, merged, union) != parts


def boundary_stable(ctx: Context, params: Mapping[str, object]) -> list[Hit]:
    """G-06 for G-02: merging one BU, region, work stream and quarter's claims across job families
    changes G-02's verdict (a split that dodges the load-bearing share, or a merge that clears
    one), or, with a frontier, G-04's verdict (G-8 item 19). It cites the merged rows only (G-3)."""
    share = _share(params)
    lines, groups = _bu_lines(ctx.plan), defaultdict(list)
    for row in (r for r in ctx.plan.rows if r.is_claim):
        groups[row.saved_in[:3], row.quarter].append(row)
    hits: list[Hit] = []
    for (stem, quarter), rows in sorted(groups.items()):
        if len({r.saved_in[3] for r in rows}) == 1:
            continue
        floor, cards = (
            share * lines[stem[0], quarter],
            tuple(sorted({c for r in rows for c in r.card_ids})),
        )
        total = sum((r.claimed_saving for r in rows), Decimal(0))
        merged = _g02_blocks(ctx, stem[2], cards, total, floor)
        pieces = any(_g02_blocks(ctx, stem[2], r.card_ids, r.claimed_saving, floor)
                     for r in rows)  # fmt: skip
        if merged == pieces and ctx.frontier is not None and _g04_flips(ctx, rows, quarter):
            cell = "/".join(stem)
            hits.append(Hit(tuple(sorted(rows, key=lambda r: (r.key, r.quarter))), (),
                            f"merging the job families of {cell} {quarter} flips G-04",
                            f"claim {cell} as one cell with one reviewer pool"))  # fmt: skip
        if merged != pieces:
            cell = "/".join(stem)
            reason = (
                f"{cell} {quarter}: each job family's claim passes G-02 alone, but merged "
                "into one cell they block, so the split hides a load-bearing claim"
                if merged
                else f"{cell} {quarter}: at least one job family's claim blocks under G-02 "
                "alone, but merged into one cell they would pass; check that the split is real"
            )
            hits.append(Hit(tuple(sorted(rows, key=lambda r: (r.key, r.quarter))), (), reason,
                            f"claim {cell} as one cell, or cite a live LAB or FIELD card of "
                            f"task class {ctx.task_map[stem[2]]} on every job family's "
                            "claim"))  # fmt: skip
    return hits


def demand_basis_graded(ctx: Context, blocked: set[int]) -> list[Hit]:
    """R-DEM-01 (ADR-0002): only fte-reduction and backfill-avoidance claims that the rule set's
    own G-01 and G-02 rules did not block (`blocked` holds their lines), with a PRIOR basis."""
    hits: list[Hit] = []
    for row in ctx.plan.rows:
        if not (row.is_claim and row.claim_type in NEEDS_DEMAND_BASIS) or row.line in blocked:
            continue
        if effective_grade(ctx.cards[row.demand_basis]) != "PRIOR":
            continue
        live = [c for c in _supporting(ctx, row) if _expiry(ctx, c) > ctx.as_of]
        best = max(live, key=lambda c: GRADE_ORDER.index(effective_grade(c)), default=None)
        support = best.card_id if best else row.card_ids[0]
        to_clear = "cite a FIELD demand basis: the work stream's own volume history"
        hits.append(Hit((row,), (support, row.demand_basis), "demand basis is PRIOR", to_clear))
    return hits


def card_signed(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    """G-10 (`docs/gate/kit-and-audit.md`, B1): a claim's supporting card is unsigned, signed
    after `as_of`, or signed by the claim's own `claim_owner` role, compared byte for byte as codes
    are (G-1). A signature records who vouches for the card; it is not authentication."""
    hits = []
    for row in (r for r in ctx.plan.rows if r.is_claim):
        for card in _supporting(ctx, row):
            sig = card.signed_by
            to_clear = f"have {card.card_id} signed by whoever vouches for it (bindline cards sign)"
            if sig is None:
                reason = "card is not signed"
            elif sig.signed_at > ctx.as_of:
                reason = f"card signed {sig.signed_at:%Y-%m-%dT%H:%M:%SZ}, after as_of"
            elif sig.role == row.claim_owner:
                reason = "card signed by the claim's own owner role"
                to_clear = "have it signed by a role that does not own the claim"
            else:
                continue
            hits.append(Hit((row,), (card.card_id,), reason, to_clear))
    return hits


def no_synthetic_support(ctx: Context, _params: Mapping[str, object]) -> list[Hit]:
    """G-12 (`docs/gate/red-team-fixes.md`, F-3): a claim whose live LAB or FIELD support is all
    synthetic, or whose demand basis is synthetic. It cites the claim row and those cards."""
    hits = []
    for row in (r for r in ctx.plan.rows if r.is_claim):
        support, why = live_support(ctx, row), []
        cards = [c.card_id for c in support] if all(c.is_synthetic for c in support) else []
        if cards:
            why.append("its live LAB or FIELD support is synthetic only")
        if row.demand_basis and ctx.cards[row.demand_basis].is_synthetic:
            cards.append(row.demand_basis)
            why.append(f"its demand basis {row.demand_basis} is synthetic")
        if why:
            to_clear = "replace the synthetic cards with measured ones (docs/kit/)"
            hits.append(Hit((row,), tuple(dict.fromkeys(cards)), " and ".join(why), to_clear))
    return hits


def _plain(value: Decimal) -> str:
    """A decimal as plain text, with no exponent or trailing zero: 10.00 is 10."""
    return format(value.normalize(), "f")


def evidenced_share(ctx: Context, params: Mapping[str, object]) -> list[Hit]:
    """G-11 (`docs/gate/red-team-fixes.md`, F-1): a BU line's counted claims, those G-02 lets pass
    with no evidence (no live LAB or FIELD supporting card, synthetic ones included, and below the
    load-bearing floor), save more than `max_unevidenced_share` of the line. It cites the line's
    `bu_total` row and every counted claim, and is placed at the line's BU; `evaluate` refuses it
    without a G-02 rule. Cutting A from them leaves (S - A) / (L - A), so the
    smallest cut that reaches the cap C is (S - C * L) / (1 - C), rounded up to 0.01."""
    share = _share(params)
    cap = Decimal(str(params.get("max_unevidenced_share", DEFAULTS["max_unevidenced_share"])))
    totals = {(r.key[0], r.quarter): r for r in ctx.plan.rows if r.row_type == "bu_total"}
    lines, counted = _bu_lines(ctx.plan), defaultdict[tuple[str, str], list[Row]](list)
    for row in (r for r in ctx.plan.rows if r.is_claim):
        line = row.saved_in[0], row.quarter
        if not live_support(ctx, row) and row.claimed_saving < share * lines[line]:  # else G-02
            counted[line].append(row)
    hits = []
    for line, rows in sorted(counted.items()):
        saving = sum((r.claimed_saving for r in rows), Decimal(0))
        if saving <= cap * lines[line]:
            continue
        percent = (saving * 100 / lines[line]).quantize(Decimal("0.1"), ROUND_CEILING)
        cut = ((saving - cap * lines[line]) / (1 - cap)).quantize(Decimal("0.01"), ROUND_CEILING)
        reason = f"unevidenced claims are {_plain(saving)} of the BU line ({_plain(percent)}%), " \
                 f"above the cap of {_plain(cap * 100)}%"  # fmt: skip
        to_clear = "attach live LAB or FIELD cards to these claims, or cut them by at least " \
                   f"{_plain(cut)}"  # fmt: skip
        total = (totals[line],) if line in totals else ()  # G-05 reports a missing total
        cited = tuple(sorted(rows, key=lambda r: (r.key, r.quarter)))
        hits.append(Hit((*total, *cited), (), reason, to_clear, line))
    return hits


CHECKS: dict[str, Callable[[Context, Mapping[str, object]], list[Hit]]] = {
    "not_expired": not_expired,
    "grade_supports": grade_supports,
    "single_claim": single_claim,
    "conserves": conserves,
    "cell_size_at_least": cell_size_at_least,
    "boundary_stable": boundary_stable,
    "queue_region": queue_region,
    "inside_validated_region": inside_validated_region,
    "card_signed": card_signed,
    "no_synthetic_support": no_synthetic_support,
    "evidenced_share": evidenced_share,
}


PARAMS: dict[str, dict[str, type]] = {"grade_supports": {"load_bearing_share": float},
                                      "boundary_stable": {"load_bearing_share": float},
                                      "cell_size_at_least": {"min_cell": int},
                                      "queue_region": {"band": float},
                                      "evidenced_share": {"max_unevidenced_share": float,
                                                          "load_bearing_share": float}}  # fmt: skip


def _bad_params(rule: Rule) -> str:
    allowed = PARAMS.get(rule.check, {})
    for key, value in rule.params.items():
        kind = allowed.get(key)
        if kind is None:
            return f"unknown parameter {key}"
        if isinstance(value, bool) or not isinstance(value, (int, float) if kind is float else int):
            return f"{key} must be a number" if kind is float else f"{key} must be an integer"
        if not 0 < value <= (1 if kind is float else 10**6):
            return f"{key} is out of range"
    return ""


def evaluate(ctx: Context, rules: Sequence[Rule]) -> list[Finding]:
    """Every rule's findings, in a fixed order (invariant i), after `cross_check`."""
    built = (*CHECKS, "demand_basis_graded")
    problems = [Problem("rules", r.id, f"check {r.check} is not built yet") for r in rules
                if r.check not in built]  # fmt: skip
    problems += [Problem("rules", r.id, why) for r in rules if (why := _bad_params(r))]
    frontier = ("queue_region", "inside_validated_region")
    problems += [Problem("rules", r.id, f"check {r.check} needs the frozen frontier (stage 5)")
                 for r in rules if r.check in frontier and ctx.frontier is None]  # fmt: skip
    flag_only = "demand_basis_graded is a FLAG only (ADR-0002)"
    problems += [Problem("rules", r.id, flag_only) for r in rules
                 if r.check == "demand_basis_graded" and r.severity != "FLAG"]  # fmt: skip
    g08_flag = "inside_validated_region is a FLAG only (G-3; G-8 item 30)"
    problems += [Problem("rules", r.id, g08_flag) for r in rules
                 if r.check == "inside_validated_region" and r.severity != "FLAG"]  # fmt: skip
    # G-8 item 10 (Jeff, 2026-11-01, for G-06; F-1 for G-11): bad params are refused above
    pair = [r for r in rules if r.check in ("grade_supports", "boundary_stable")
            and not _bad_params(r)]  # fmt: skip
    if (
        any(r.check == "boundary_stable" for r in pair)
        and len({_share(r.params) for r in pair}) > 1
    ):
        problems += [Problem("rules", r.id, "load_bearing_share differs between G-02 and G-06")
                     for r in pair if r.check == "boundary_stable"]  # fmt: skip
    trio = [*pair, *(r for r in rules if r.check == "evidenced_share" and not _bad_params(r))]
    g11 = [r for r in rules if r.check == "evidenced_share"]
    if g11 and not any(r.check == "grade_supports" for r in rules):  # else G-02's blocks go unseen
        problems += [Problem("rules", r.id, "evidenced_share needs a grade_supports (G-02) rule "
                             "in the same rules folder") for r in g11]  # fmt: skip
    elif g11 and len({_share(r.params) for r in trio}) > 1:
        problems += [Problem("rules", r.id, "load_bearing_share must be one value across G-02, "
                             "G-06 and G-11") for r in g11]  # fmt: skip
    if problems:
        raise InputRefused(problems)
    cross_check(ctx.plan, ctx.cards, ctx.task_map, ctx.reviewed)
    found = [
        Finding.of(rule, hit)
        for rule in rules
        if rule.check in CHECKS
        for hit in CHECKS[rule.check](ctx, rule.params)
    ]
    blocked = {r.line for f in found if f.rule.check in ("not_expired", "grade_supports")
               for r in f.rows}  # fmt: skip
    found += [
        Finding.of(rule, hit)
        for rule in rules
        if rule.check == "demand_basis_graded"
        for hit in demand_basis_graded(ctx, blocked)
    ]
    order = {"BLOCK": 0, "FLAG": 1}

    def key(f: Finding) -> tuple[object, ...]:  # design G-4: severity, bu, quarter, cell, rule
        cited = [(r.key[0], r.quarter, r.key) for r in f.rows]
        return (order[f.severity], f.place, cited, f.rule.id, f.cards, f.reason)

    return sorted(found, key=key)
