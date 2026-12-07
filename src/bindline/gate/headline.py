"""The headline (`docs/gate/design.md`, G-4): each claim's disposition, totals for each quarter,
BU and owner, and `blocked_claims.html`, the headline on one page with the disposition bar.

A claim's disposition is the first that holds: blocked (a BLOCK cites it as a claim), overridden (a
named approver overrode a BLOCK on it, `gate/overrides.py`), flagged (a FLAG does), supported (it
has a live supporting card graded LAB or FIELD), synthetic (all such cards are synthetic,
`docs/gate/red-team-fixes.md`, F-3), else unevidenced (it passes only because it is not
load-bearing, G-3). G-05 cites a BU total, never a claim, so its
blocks are listed with the others and change no claim's disposition. A claim counts toward the BU
of its `saved_in` cell (G-2). The page is built from the run's findings alone: no script, no link
and no clock, so row order cannot change it (invariant i). The overridden column, its key and its
sections appear only when the rules folder has an overrides file, so a run without one writes the
page it always did.
"""

import html
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal
from typing import TYPE_CHECKING

from bindline.gate.checks import Context, Finding, live_support
from bindline.gate.plan import Row

if TYPE_CHECKING:
    from bindline.gate.overrides import Applied, Override

DISPOSITIONS = ("blocked", "flagged", "supported", "synthetic", "unevidenced")
WITH_OVERRIDES = ("blocked", "overridden", "flagged", "supported", "synthetic", "unevidenced")
LABELS = {
    "claimed": "Claimed savings",
    "blocked": "Blocked by gate",
    "overridden": "Block overridden by a named approver",
    "flagged": "Flagged for review",
    "supported": "Supported by live evidence",
    "synthetic": "Supported only by synthetic cards",
    "unevidenced": "Passes, no live LAB or FIELD evidence",
}
Group = tuple[str, str, str]  # quarter, BU, owner
CSS = """body{font:15px/1.45 system-ui,sans-serif;margin:24px;color:#1d1d1f;background:#fff}
table{border-collapse:collapse;margin:12px 0}
th,td{border-bottom:1px solid #ddd;padding:4px 10px;text-align:left;vertical-align:middle}
td{white-space:nowrap}td.n{text-align:right;font-variant-numeric:tabular-nums}
.bar{display:flex;width:320px;height:14px;background:#eee}
.blocked{background:#c62828}.flagged{background:#e0a100}
.supported{background:#2e7d32}.synthetic{background:#a5d6a7}.unevidenced{background:#9e9e9e}
.key i{display:inline-block;width:10px;height:10px;margin:0 4px 0 14px}
"""


def cited_claims(found: Finding) -> tuple[Row, ...]:
    """The claim rows a finding cites as claims: G-07's second row is the cell, not a claim."""
    rows = found.rows[:1] if found.rule.check == "cell_size_at_least" else found.rows
    return tuple(row for row in rows if row.is_claim)


def dispositions(
    ctx: Context, findings: Sequence[Finding], overridden: frozenset[int] = frozenset()
) -> dict[int, str]:
    """Each claim's plan line and its disposition; `overridden` holds the plan lines of claims
    with an overridden block."""
    marks: dict[int, set[str]] = defaultdict(set)
    for found in findings:
        for row in cited_claims(found):
            marks[row.line].add(found.severity)
    out = {}
    for row in (r for r in ctx.plan.rows if r.is_claim):
        if "BLOCK" in marks[row.line]:
            out[row.line] = "blocked"
        elif row.line in overridden:
            out[row.line] = "overridden"
        elif marks[row.line]:
            out[row.line] = "flagged"
        elif support := live_support(ctx, row):
            synthetic = all(card.is_synthetic for card in support)
            out[row.line] = "synthetic" if synthetic else "supported"
        else:
            out[row.line] = "unevidenced"
    return out


def totals(
    ctx: Context, findings: Sequence[Finding], overridden: frozenset[int] | None = None
) -> dict[Group, dict[str, Decimal]]:
    """Claimed savings and each disposition's share, by quarter, BU and owner, sorted. With
    `overridden` (the rules folder has an overrides file), the overridden disposition too."""
    disposition = dispositions(ctx, findings, overridden or frozenset())
    names = DISPOSITIONS if overridden is None else WITH_OVERRIDES
    out: dict[Group, dict[str, Decimal]] = {}
    for row in (r for r in ctx.plan.rows if r.is_claim):
        group = (row.quarter, row.saved_in[0], row.claim_owner)
        sums = out.setdefault(group, dict.fromkeys(("claimed", *names), Decimal(0)))
        sums["claimed"] += row.claimed_saving
        sums[disposition[row.line]] += row.claimed_saving
    return dict(sorted(out.items()))


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


def _bar(sums: dict[str, Decimal]) -> str:
    parts = []
    for name in (n for n in WITH_OVERRIDES if n in sums):
        if sums[name]:
            width = (sums[name] * 100 / sums["claimed"]).quantize(Decimal("0.01"))
            title = f"{LABELS[name]}: {sums[name]}"
            parts.append(f'<i class="{name}" style="width:{width}%" title="{_e(title)}"></i>')
    return f'<div class="bar">{"".join(parts)}</div>'


def _where(found: Finding) -> str:
    if found.pool:  # an unchecked pool (G-8 item 21)
        return f"unchecked pool {found.pool}, {found.place[1]}"
    if not found.rows:
        return f"{found.place[0]} total {found.place[1]}"
    return "; ".join(_cell(row) for row in found.rows)


def _cell(row: Row) -> str:
    if row.row_type == "bu_total":
        return f"{row.key[0]} total {row.quarter}"
    own, target = "/".join(row.key), "/".join(row.saved_in)
    return f"{own} {row.quarter}" + (f" (saved in {target})" if target != own else "")


def _items(findings: Sequence[Finding], severity: str) -> str:
    items = [
        f"<li><b>{_e(f.rule.id)}</b> ({_e(f.rule.owner)}, {_e(f.rule.citation)}): "
        f"{_e(_where(f))}. {_e(f.reason)}. <b>To clear:</b> {_e(f.to_clear)}.</li>"
        for f in findings
        if f.severity == severity
    ]
    return f"<ul>{''.join(items)}</ul>" if items else "<p>None.</p>"


def _overridden(
    applied: Sequence["Applied"], unused: Sequence[tuple["Override", str]]
) -> list[str]:
    items = [
        f"<li><b>{_e(a.finding.rule.id)}</b>: {_e(_where(a.finding))}. {_e(a.finding.reason)}. "
        f"<b>Overridden by</b> {_e(a.override.approver)} ({_e(a.override.approver_role)}), "
        f"{a.override.approved_at:%Y-%m-%d}, until {a.override.expires_at:%Y-%m-%d}, "
        f"for a claim of at most {_e(a.override.cap)}: "
        f"{_e(a.override.reason)}</li>"
        for a in applied
    ]
    idle = [
        f"<li>Override {o.index} ({_e(o.rule_id)}, {_e('/'.join(o.cell))} {_e(o.quarter)}, "
        f"approver {_e(o.approver)}): not applied, {_e(why)}.</li>"
        for o, why in unused
    ]
    return [
        "<h2>Overridden: who approved each</h2>",
        f"<ul>{''.join(items)}</ul>" if items else "<p>None.</p>",
        "<h2>Overrides not applied</h2>",
        f"<ul>{''.join(idle)}</ul>" if idle else "<p>None.</p>",
    ]


def page(
    ctx: Context,
    findings: Sequence[Finding],
    as_of: str,
    run_id: str,
    overrides: tuple[Sequence["Applied"], Sequence[tuple["Override", str]]] | None = None,
) -> bytes:
    """`blocked_claims.html`: totals with the disposition bar, then what would clear each block.
    `overrides` holds the applied and the unused overrides when the rules folder has the file."""
    applied = overrides[0] if overrides else ()
    lines = frozenset(r.line for a in applied for r in cited_claims(a.finding))
    names = DISPOSITIONS if overrides is None else WITH_OVERRIDES
    heads = ["Quarter", "BU", "Owner", *(LABELS[k] for k in ("claimed", *names)), ""]
    rows = [
        "<tr>"
        + "".join(f"<td>{_e(part)}</td>" for part in group)
        + "".join(f'<td class="n">{_e(sums[k])}</td>' for k in ("claimed", *names))
        + f"<td>{_bar(sums)}</td></tr>"
        for group, sums in totals(ctx, findings, None if overrides is None else lines).items()
    ]
    table = (
        f"<table><tr>{''.join(f'<th>{_e(h)}</th>' for h in heads)}</tr>{''.join(rows)}</table>"
        if rows
        else "<p>The plan has no claims.</p>"
    )
    key = "".join(f'<i class="{name}"></i>{_e(LABELS[name])}' for name in names)
    style = CSS if overrides is None else CSS + ".overridden{background:#6a1b9a}\n"
    body = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8"><title>Gate headline</title>',
        f"<style>{style}</style></head><body>",
        "<h1>Gate headline</h1>",
        f"<p>As of {_e(as_of)}. Amounts in {_e(ctx.plan.unit)}. Run {_e(run_id)}.</p>",
        "<h2>Claimed savings by quarter, BU and owner</h2>",
        f'<p class="key">{key}</p>',
        table,
        "<h2>Blocked: what would clear each block</h2>",
        _items(findings, "BLOCK"),
        *([] if overrides is None else _overridden(*overrides)),
        "<h2>Flagged for review</h2>",
        _items(findings, "FLAG"),
        "<p>Every line is in blocked_claims.csv with its card, grade and expiry; receipt.json "
        "holds the hash of every input and output.</p>"
        if overrides is None
        else "<p>Every block and flag is in blocked_claims.csv, and every overridden block in "
        "overridden_claims.csv, each with its card; receipt.json holds the hash of every input "
        "and output.</p>",
        "</body></html>",
    ]
    return ("\n".join(body) + "\n").encode("utf-8")
