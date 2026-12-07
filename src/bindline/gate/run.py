"""`bindline check`: one gate run, its outputs and its exit code (`docs/gate/design.md`, G-4).

The run reads the plan, the card folder (with its `events.csv`) and the rules folder (with its
`task_classes.toml` and optional `frontier.toml`), evaluates every rule against the frozen
frontier through `adapter.Adapter` (gate step 6), and writes into `--out`:
- `blocked_claims.csv`: one line per BLOCK or FLAG and cited row, in `evaluate`'s fixed order;
- `blocked_claims.html`: the headline on one page (`headline.py`);
- `receipt.json`: the SHA-256 of every input and output, `as_of`, the gate's source,
  `previous`, the SHA-256 of the receipt that was already in `--out` (else null), and
  `synthetic_cards`, the sorted ids of the card folder's synthetic cards.

The closing line is "STATUS: N findings[, K overridden][; CLAUSE][; CLAUSE]; outputs in DIR", where
STATUS is blocked or flagged; with neither, "no findings" stands for "STATUS: N findings". Each
CLAUSE is printed only when it applies: "N claims (X UNIT) pass with no live LAB or FIELD
evidence", then "N claims (X UNIT) are supported only by synthetic cards"; for one claim, "1 claim
(X UNIT) passes ..." and "1 claim (X UNIT) is supported ..." (G-4).

`run_id`, written on every CSV line, is the SHA-256 of the inputs' digests and `as_of`, so a line
names its run without the CSV hashing itself. Any refusal writes nothing, prints each problem
and exits 30. Exit codes: 0 no findings, 10 FLAGs only, 20 at least one BLOCK, 30 refusal, 2 usage.
"""

import argparse
import csv
import hashlib
import io
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from bindline import __version__
from bindline.cards.model import effective_expiry, effective_grade
from bindline.cards.text import say
from bindline.cards.validate import as_of_instant
from bindline.gate import overrides
from bindline.gate.adapter import Adapter, chosen
from bindline.gate.checks import Context, Finding, evaluate
from bindline.gate.headline import cited_claims, dispositions, page
from bindline.gate.plan import PlanRefused, parse_plan
from bindline.gate.registry import (
    INSTANT,
    NOT_RULES,
    InputRefused,
    fired_for,
    load_cards,
    load_events,
    load_frontier_settings,
    load_reviewed,
    load_rules,
    load_task_map,
    load_vocabulary,
)

COLUMNS = (
    "severity", "rule_id", "rule_owner", "rule_citation", "bu", "region", "work_stream",
    "job_family", "quarter", "claim", "unit", "card_id", "grade", "expires_at", "reason",
    "to_clear", "run_id",
)  # fmt: skip
OUTPUTS = ("blocked_claims.csv", "blocked_claims.html", "receipt.json")
OVERRIDDEN = "overridden_claims.csv"  # written only when the rules folder has overrides.toml
EXIT = {"clean": 0, "flagged": 10, "blocked": 20, "refused": 30, "usage": 2}
CLAUSES = (("unevidenced", ("passes", "pass"), "with no live LAB or FIELD evidence"),
           ("synthetic", ("is", "are"), "supported only by synthetic cards"))  # fmt: skip
GATE = Path(__file__).resolve().parent


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_plan(data: bytes) -> bytes:
    """The plan's header and its rows sorted, LF endings: row order does not change its hash.
    Bytes that are not UTF-8 pass through unchanged, so `parse_plan` is the one to refuse them."""
    text = data.decode("utf-8-sig", "surrogateescape").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.rstrip("\n").split("\n")
    return ("\n".join([lines[0], *sorted(lines[1:])]) + "\n").encode("utf-8", "surrogateescape")


def inputs(plan: Path, cards: Path, rules: Path) -> dict[str, str]:
    """The SHA-256 of each input file, keyed by a stable name."""
    out = {"plan (canonical)": sha256(canonical_plan(plan.read_bytes()))}
    files = [("cards", cards, p) for p in [*sorted(cards.glob("*.json")), cards / "events.csv"]]
    files += [("rules", rules, p) for p in sorted(rules.rglob("*")) if p.is_file()
              and not any(part.startswith(".") for part in p.relative_to(rules).parts)]  # fmt: skip
    for label, folder, path in files:
        out[f"{label}/{path.relative_to(folder).as_posix()}"] = sha256(path.read_bytes())
    return out


def previous_receipt(out: Path) -> str | None:
    path = out / "receipt.json"
    return sha256(path.read_bytes()) if path.is_file() else None


def csv_bytes(findings: Sequence[Finding], ctx: Context, run_id: str) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for found in findings:
        cards = [ctx.cards[c] for c in found.cards]
        expiry = [effective_expiry(c, fired_for(c, ctx.events)) for c in cards]
        card_cols = [
            ";".join(found.cards),
            ";".join(effective_grade(c) for c in cards),
            ";".join(f"{e:%Y-%m-%dT%H:%M:%SZ}" for e in expiry),
        ]
        rule = found.rule
        head = [found.severity, rule.id, rule.owner, rule.citation]
        tail = [found.reason, found.to_clear, run_id]
        for row in found.rows or (None,):
            where = (
                [*row.key, row.quarter, str(row.claimed_saving)]
                if row
                else [found.place[0], "*", "*", "*", found.place[1], ""]
            )
            writer.writerow([*head, *where, ctx.plan.unit, *card_cols, *tail])
    return out.getvalue().encode("utf-8")


def clauses(ctx: Context, findings: Sequence[Finding], overridden: frozenset[int]) -> str:
    """The closing line's clauses: the claims that pass with no live LAB or FIELD evidence, and
    those supported only by synthetic cards, each with its count and saving (G-4)."""
    disposition = dispositions(ctx, findings, overridden)
    out = ""
    for name, (one, many), says in CLAUSES:
        rows = [r for r in ctx.plan.rows if r.is_claim and disposition[r.line] == name]
        if rows:
            saving = sum((r.claimed_saving for r in rows), Decimal(0))
            noun, verb = ("claim", one) if len(rows) == 1 else ("claims", many)
            out += f"; {len(rows)} {noun} ({saving} {ctx.plan.unit}) {verb} {says}"
    return out


def _usage(plan: Path, cards: Path, rules: Path, as_of: datetime, out: Path) -> str:
    """A usage error, or "": a non-UTC `as_of`, or an `--out` inside an input or over the plan."""
    stamp = f"{as_of:%Y-%m-%dT%H:%M:%S}Z"
    if not INSTANT.fullmatch(stamp) or as_of.utcoffset() or as_of.microsecond:
        return "--as-of must be a UTC instant YYYY-MM-DDTHH:MM:SSZ"
    target = out.resolve()
    clash = any((target / name).resolve() == plan.resolve() for name in (*OUTPUTS, OVERRIDDEN))
    if clash or any(target.is_relative_to(folder.resolve()) for folder in (cards, rules)):
        return "--out must not be inside --cards or --rules or hold the plan"
    return ""


def _write(out: Path, files: Sequence[tuple[str, bytes]]) -> str:
    """Stage every file, then rename each into place; "" or the reason it cannot."""
    try:
        out.mkdir(parents=True, exist_ok=True)
        if any((out / name).exists() and not (out / name).is_file() for name, _ in files):
            raise IsADirectoryError(out)
        for name, data in files:
            (out / f".{name}.tmp").write_bytes(data)
        for name, _ in files:
            (out / f".{name}.tmp").replace(out / name)
    except OSError as exc:
        return f"cannot write --out {out} ({type(exc).__name__})"
    return ""


def check(plan: Path, cards: Path, rules: Path, as_of: datetime, out: Path) -> int:
    """One gate run; returns the exit code."""
    if problem := _usage(plan, cards, rules, as_of, out):
        sys.stdout.write(say(f"usage: {problem}"))
        return EXIT["usage"]
    try:
        before, data = inputs(plan, cards, rules), plan.read_bytes()
        events, task_map = (
            load_events(cards / "events.csv"),
            load_task_map(rules / "task_classes.toml"),
        )
        reviewed = load_reviewed(rules / "task_classes.toml")
        vocab = load_vocabulary(rules / "task_classes.toml")  # A-0006 Change 7
        registry = load_cards(cards, vocab)
        hours, limits = load_frontier_settings(rules / NOT_RULES[1])
        frontier = Adapter(chosen(registry, events, as_of), hours, limits)  # G-8 items 23-29
        plan_rows = parse_plan(data, vocab.owners)
        ctx = Context(plan_rows, registry, events, task_map, as_of, reviewed, frontier)
        rule_list = load_rules(rules, vocab.owners)
        found = overrides.load(rules, rule_list, vocab.owners)  # design B2; None: no file
        findings, applied, unused = overrides.apply(evaluate(ctx, rule_list), found or [], as_of)
        digests, prior = inputs(plan, cards, rules), previous_receipt(out)
        digests_read = {**before, "plan (canonical)": sha256(canonical_plan(data))}
        if changed := sorted(
            k
            for k in {*before, *digests}
            if not before.get(k) == digests.get(k) == digests_read.get(k)
        ):
            sys.stdout.write(say(f"REFUSE inputs: changed during the run: {', '.join(changed)}"))
            return EXIT["refused"]  # the receipt must hash what was judged
    except (PlanRefused, InputRefused) as refused:
        sys.stdout.write(f"{refused}\n")
        return EXIT["refused"]
    except OSError as exc:
        sys.stdout.write(say(f"REFUSE {exc.filename or plan}: cannot read ({type(exc).__name__})"))
        return EXIT["refused"]
    instant = f"{as_of.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
    run_id = sha256(json.dumps([digests, instant], sort_keys=True).encode())
    table = csv_bytes(findings, ctx, run_id)
    headline = page(ctx, findings, instant, run_id, None if found is None else (applied, unused))
    files = [(OUTPUTS[0], table), (OUTPUTS[1], headline)]
    if found is not None:
        files.append((OVERRIDDEN, overrides.csv_bytes(applied, ctx.plan.unit, run_id)))
    sources = [
        *sorted(GATE.glob("*.py")),
        *sorted((GATE.parent / "cards").glob("*.py")),
        *sorted((GATE.parent / "frontier").glob("*.py")),
    ]  # G-04 and G-08 read it
    receipt: Mapping[str, object] = {
        "as_of": instant,
        "gate_source": {f"{p.parent.name}/{p.name}": sha256(p.read_bytes()) for p in sources},
        "inputs": digests,
        "outputs": {name: sha256(data) for name, data in files},
        "previous": prior,
        "run_id": run_id,
        "synthetic_cards": sorted(c for c, card in registry.items() if card.is_synthetic),
        "version": __version__,
    }
    body = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if problem := _write(out, (*files, (OUTPUTS[2], body))):
        sys.stdout.write(say(f"usage: {problem}"))
        return EXIT["usage"]
    if found is None and (out / OVERRIDDEN).is_file():
        (out / OVERRIDDEN).unlink()  # a stale copy from a run that had an overrides file
    severities = {f.severity for f in findings}
    status = "blocked" if "BLOCK" in severities else "flagged" if severities or applied else "clean"
    head = "no findings" if status == "clean" else f"{status}: {len(findings)} findings"
    extra = f", {len(applied)} overridden" if found is not None else ""
    lines = frozenset(r.line for a in applied for r in cited_claims(a.finding))
    tail = clauses(ctx, findings, lines)
    sys.stdout.write(say(f"{head}{extra}{tail}; outputs in {out}"))
    return EXIT[status]


def utc_instant(text: str) -> datetime:
    """`--as-of` exactly as COMMON §1 writes instants (Fable m4 on #76)."""
    if not INSTANT.fullmatch(text):
        raise argparse.ArgumentTypeError(f"--as-of must be YYYY-MM-DDTHH:MM:SSZ, not {text!r}")
    return as_of_instant(text)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("plan", type=Path, help="the plan CSV")
    parser.add_argument("--cards", required=True, type=Path, help="card folder with events.csv")
    parser.add_argument("--rules", required=True, type=Path, help="rules folder")
    parser.add_argument("--as-of", required=True, type=utc_instant, help="YYYY-MM-DDTHH:MM:SSZ")
    parser.add_argument("--out", required=True, type=Path, help="output folder")
