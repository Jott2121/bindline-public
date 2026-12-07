"""`bindline view`: one static, read-only page of a gate run's output folder (S16-5, ADR-0038).

It reads `blocked_claims.csv`, `blocked_claims.html` and `receipt.json`, and `overridden_claims.csv`
and `capacity_bridge.csv` when the folder has them, and writes one self-contained page, by default
`FOLDER/view.html`, inside the run folder itself: the headline counts and the totals by quarter,
BU and owner; every claim the CSV cites with its verdict and what would clear it; each cited card
with its grade and expiry; and every hash in the receipt, the outputs checked against the files
beside it. A required output the receipt does not list counts as a mismatch, and so does an
`overridden_claims.csv` it does not list, since the gate lists that file whenever it writes it; the
bridge, which the gate never writes, only says it is not covered by the receipt. A card
shows as expired when its expiry is at or before as_of, as the gate's check does; its
measured_at is not checked here. A Capacity Bridge is a table, never a chart (ADR-0004). The page
has no script, no link and no network reference, every value from the run is HTML-escaped, and
the same folder gives the same bytes (no clock). It writes nothing else, and `bindline check`
never writes it; nor does a re-run of `check` remove an old `view.html`, which then still shows
the earlier run until `view` is run again.

Exit codes: 0 page written; 40 the folder is not a complete, readable gate run (nothing written);
41 the page cannot be written there, or the target is a run file or a symlink; 2 usage. The page
is written to a temp file beside the target, created exclusively under a name from the page's
SHA-256, so it gets the mode any new file gets under the user's umask (no chmod), then renamed onto
it. The codes avoid check's 0/10/20/30 meanings and 3.
"""

import argparse
import csv
import hashlib
import html
import io
import json
import re
import sys
from collections.abc import Iterable, Sequence
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path

from bindline.gate.checks import Finding
from bindline.gate.headline import LABELS, cited_claims
from bindline.gate.plan import Row
from bindline.gate.registry import Rule
from bindline.gate.run import COLUMNS, OUTPUTS, OVERRIDDEN

Lines = list[dict[str, str]]  # blocked_claims.csv, one dict per line
CELL_SIZE = re.compile(r"cell (\S+) of \d+ people is below \d+")  # checks.cell_size_at_least
BRIDGE = "capacity_bridge.csv"
LISTED = tuple(n for n in OUTPUTS if n != "receipt.json")  # the receipt cannot list its own hash
EXIT = {"written": 0, "incomplete": 40, "unwritable": 41}
CSS = """body{font:15px/1.45 system-ui,sans-serif;margin:24px;color:#1d1d1f;background:#fff}
table{border-collapse:collapse;margin:8px 0 20px}
th,td{border-bottom:1px solid #ccc;padding:4px 8px;text-align:left;vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums}ul{margin:0;padding-left:18px}
.h{font:12px ui-monospace,monospace;word-break:break-all}
.BLOCK{color:#b71c1c;font-weight:600}.FLAG{color:#8a5a00;font-weight:600}
.warn{border:2px solid #b71c1c;padding:8px}
@media print{body{margin:0;font-size:11px}tr{page-break-inside:avoid}h2{page-break-after:avoid}}
"""
HOW = (
    "How to check these: run shasum -a 256 FILE (macOS) or sha256sum FILE (Linux) and compare "
    "it with the row. The outputs above are already checked against the files in this folder. "
    "The plan's hash is of its canonical form (its header, then its rows sorted, LF endings), "
    "and gate_source is src/bindline at the run's version."
)


class UnreadableError(Exception):
    """The folder is not a complete, readable gate run: exit 40."""


class _FirstTable(HTMLParser):
    """The text of each cell of the first table in `blocked_claims.html` (the totals)."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.state = "before"
        self.cell: list[str] | None = None

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table" and self.state == "before":
            self.state = "in"
        elif self.state == "in" and tag == "tr":
            self.rows.append([])
        elif self.state == "in" and tag in ("td", "th") and self.rows:
            self.cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.cell is not None:
            self.rows[-1].append("".join(self.cell).strip())
            self.cell = None
        elif tag == "table" and self.state == "in":
            self.state = "after"

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(data)


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _table(
    head: Sequence[str], rows: Iterable[Sequence[str]], numeric: int = 99, mono: int = -1
) -> str:
    """A table of escaped cells; columns from `numeric` on are right-aligned, `mono` a hash."""

    def cls(i: int) -> str:
        return ' class="h"' if i == mono else ' class="n"' if i >= numeric else ""

    body = "".join(
        "<tr>" + "".join(f"<td{cls(i)}>{_e(c)}</td>" for i, c in enumerate(r)) + "</tr>"
        for r in rows
    )
    return f"<table><tr>{''.join(f'<th>{_e(h)}</th>' for h in head)}</tr>{body}</table>"


def _amount(text: str, where: str) -> Decimal:
    try:
        return Decimal(text)
    except InvalidOperation:
        raise UnreadableError(f"{where}: {text[:40]!r} is not a number") from None


def _read(folder: Path) -> dict[str, bytes]:
    needed = (*OUTPUTS, *(n for n in (OVERRIDDEN, BRIDGE) if (folder / n).is_file()))
    if missing := [n for n in OUTPUTS if not (folder / n).is_file()]:
        raise UnreadableError(f"{folder} is not a complete gate run: missing {', '.join(missing)}")
    try:
        return {name: (folder / name).read_bytes() for name in needed}
    except OSError as exc:
        raise UnreadableError(f"cannot read {folder} ({type(exc).__name__})") from None


def _parse(raw: dict[str, bytes]) -> tuple[Lines, list[list[str]], dict[str, object]]:
    """The CSV's lines, the totals table's rows (header first) and the receipt."""
    try:
        receipt = json.loads(raw["receipt.json"])
        reader = csv.DictReader(io.StringIO(raw["blocked_claims.csv"].decode("utf-8")))
        lines = list(reader)
        page = _FirstTable()
        page.feed(raw["blocked_claims.html"].decode("utf-8"))
    except (ValueError, csv.Error) as exc:
        raise UnreadableError(
            f"a run file is not UTF-8, CSV or JSON ({type(exc).__name__})"
        ) from None
    short_or_long = any(None in r or None in r.values() for r in lines)  # cells missing or extra
    if tuple(reader.fieldnames or ()) != COLUMNS or short_or_long:
        raise UnreadableError("blocked_claims.csv: its header or a line is not the gate's")
    keys = ("as_of", "run_id", "inputs", "outputs", "gate_source")
    if not isinstance(receipt, dict) or not all(k in receipt for k in keys):
        raise UnreadableError(f"receipt.json: it lacks one of {', '.join(keys)}")
    if any(not isinstance(receipt[k], dict) for k in keys[2:]):
        raise UnreadableError("receipt.json: inputs, outputs and gate_source must be objects")
    rows = page.rows
    if rows and (head := [h for h in rows[0] if h]):
        rows = [head, *(r[: len(head)] for r in rows[1:])]
    return lines, rows, receipt


def _key(line: dict[str, str]) -> str:
    return "/".join(line[c] for c in ("bu", "region", "work_stream", "job_family"))


def _row(index: int, line: dict[str, str]) -> Row:
    """A CSV line as the plan row `cited_claims` reads: its type, key and claimed saving."""
    key = (line["bu"], line["region"], line["work_stream"], line["job_family"])
    kind = "bu_total" if key[1:] == ("*", "*", "*") else "cell"
    saving = _amount(line["claim"], f"blocked_claims.csv line {index + 2}")
    return Row(index, kind, key, line["quarter"], 0, line["unit"], Decimal(0), saving, key,
               "", "", (), "", "", None, None)  # fmt: skip


def _findings(lines: Lines) -> list[tuple[Finding, int, Lines]]:
    """The CSV's lines as the gate's findings, as far as `cited_claims` reads them, each with its
    first line's index: one per line, except that a cell-size finding's claim line is followed by
    its saved-in cell's line (`run.csv_bytes`), named in the reason the check writes."""
    out, i = [], 0
    while i < len(lines):
        group, size = [lines[i]], CELL_SIZE.fullmatch(lines[i]["reason"])
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        if (
            size
            and nxt
            and _key(lines[i]) != size[1]
            and _key(nxt) == size[1]
            and all(nxt[c] == lines[i][c] for c in ("rule_id", "reason", "quarter"))
        ):
            group.append(nxt)
        first = group[0]
        rule = Rule(first["rule_id"], first["rule_owner"], "", first["rule_citation"],
                    first["severity"], "cell_size_at_least" if size else "", {})  # fmt: skip
        rows = tuple(_row(i + k, g) for k, g in enumerate(group) if g["claim"])
        place = (first["bu"], first["quarter"])
        found = Finding(
            first["severity"], rule, rows, (), first["reason"], first["to_clear"], place
        )
        out.append((found, i, group))
        i += len(group)
    return out


def _split(lines: Lines) -> tuple[dict[str, Lines], list[tuple[str, dict[str, str]]]]:
    """The claims the CSV cites, by the gate's own rule (`headline.cited_claims`), each with its
    lines; and the other cited rows: BU totals, saved-in cells and lines with no row."""
    claims: dict[str, Lines] = {}
    others: list[tuple[str, dict[str, str]]] = []
    for found, start, group in _findings(lines):
        cited = {row.line for row in cited_claims(found)}
        for k, line in enumerate(group):
            if start + k in cited:
                claims.setdefault(f"{_key(line)} {line['quarter']}", []).append(line)
                continue
            kind = (
                "no row (a BU or pool line)" if not line["claim"]
                else "BU total row" if line["region"] == "*"
                else "saved-in cell of a cell-size finding" if k
                else "cell with no claimed saving"
            )  # fmt: skip
            others.append((kind, line))
    return claims, others


def _column(totals: list[list[str]], label: str) -> str:
    """The sum of one column of the gate's totals table, by its heading."""
    if not totals or label not in totals[0]:
        return "0" if not totals else "not in blocked_claims.html"
    i = totals[0].index(label)
    cells = (_amount(r[i], f"blocked_claims.html {label}") for r in totals[1:] if len(r) > i)
    return str(sum(cells, Decimal(0)))


def _headline(lines: Lines, claims: dict[str, Lines], totals: list[list[str]]) -> str:
    verdicts = {k: _verdict(v) for k, v in claims.items()}
    severities = [line["severity"] for line in lines]
    status = "blocked" if "BLOCK" in severities else "flagged" if severities else "no findings"
    saving = {v: _column(totals, LABELS[k]) for v, k in (("BLOCK", "blocked"), ("FLAG", "flagged"))}
    rows = [
        ("Status", status),
        ("Lines in blocked_claims.csv", str(len(lines))),
        ("BLOCK lines", str(severities.count("BLOCK"))),
        ("FLAG lines", str(severities.count("FLAG"))),
        ("Claims blocked", str(list(verdicts.values()).count("BLOCK"))),
        ("Claims flagged, not blocked", str(list(verdicts.values()).count("FLAG"))),
        ("Claimed saving on blocked claims", str(saving["BLOCK"])),
        ("Claimed saving on flagged claims", str(saving["FLAG"])),
    ]
    return _table(("Headline", "Value"), rows, numeric=1)


def _verdict(cited: Lines) -> str:
    return "BLOCK" if any(line["severity"] == "BLOCK" for line in cited) else "FLAG"


def _claims(claims: dict[str, Lines]) -> str:
    out = []
    for key, cited in claims.items():
        verdict, unit = _verdict(cited), cited[0]["unit"]
        found = "".join(
            f"<li><b>{_e(c['rule_id'])}</b> {_e(c['severity'])} ({_e(c['rule_owner'])}): "
            f"{_e(c['reason'])}</li>"
            for c in cited
        )
        clear = "".join(f"<li>{_e(c['to_clear'])}</li>" for c in cited)
        cards = sorted({card for c in cited for card in c["card_id"].split(";") if card})
        out.append(
            f'<tr><td class="{verdict}">{verdict}</td><td>{_e(key)}</td>'
            f'<td class="n">{_e(cited[0]["claim"])} {_e(unit)}</td><td><ul>{found}</ul></td>'
            f"<td><ul>{clear}</ul></td><td>{_e(', '.join(cards) or 'none (rows cited)')}</td></tr>"
        )
    head = ("Verdict", "Claim (cell, quarter)", "Claimed", "Findings", "To clear", "Cards")
    if not out:
        return "<p>blocked_claims.csv has no lines: nothing is blocked or flagged.</p>"
    return f"<table><tr>{''.join(f'<th>{_e(h)}</th>' for h in head)}</tr>{''.join(out)}</table>"


def _others(others: list[tuple[str, dict[str, str]]]) -> str:
    head = ("Kind", "Severity", "Rule", "Row (cell, quarter)", "Claim", "Reason", "To clear")
    rows = [(kind, x["severity"], x["rule_id"], f"{_key(x)} {x['quarter']}", x["claim"],
             x["reason"], x["to_clear"]) for kind, x in others]  # fmt: skip
    return _table(head, rows) if rows else "<p>None.</p>"


def _cards(lines: Lines, receipt: dict[str, object]) -> str:
    seen: dict[str, tuple[str, str, set[str]]] = {}
    for line in lines:
        parts = [line[c].split(";") for c in ("card_id", "grade", "expires_at")]
        for card, grade, expiry in zip(*parts, strict=False):
            if card:
                seen.setdefault(card, (grade, expiry, set()))[2].add(line["rule_id"])
    listed = receipt.get("synthetic_cards")
    synthetic = listed if isinstance(listed, list) else []
    as_of = str(receipt["as_of"])
    rows = [
        (card, grade, expiry, "expired" if expiry <= as_of else "not expired at as_of",
         "yes" if card in synthetic else "no", ", ".join(sorted(rules)))
        for card, (grade, expiry, rules) in sorted(seen.items())
    ]  # fmt: skip
    head = ("Card", "Grade", "Expires", f"At {as_of}", "Synthetic", "Cited by")
    note = (
        "<p>Expired means the expiry is at or before as_of, as the gate checks it. A card's "
        "measured_at is not checked here.</p>"
    )
    return _table(head, rows) + note if rows else "<p>No card is cited.</p>"


def _hashes(raw: dict[str, bytes], receipt: dict[str, object]) -> tuple[str, int]:
    rows, bad = [], 0
    for group in ("outputs", "inputs", "gate_source"):
        listed = receipt[group]
        for name, digest in sorted(listed.items()) if isinstance(listed, dict) else ():
            check = "not in this folder"
            if group == "outputs":
                ok = name in raw and hashlib.sha256(raw[name]).hexdigest() == digest
                check, bad = ("matches", bad) if ok else ("DOES NOT MATCH", bad + 1)
            rows.append((group, name, str(digest), check))
        if group == "outputs":
            expected = (*LISTED, *(n for n in (OVERRIDDEN,) if n in raw))  # never the bridge
            for name in (n for n in expected if not isinstance(listed, dict) or n not in listed):
                rows.append((group, name, "none", "NOT IN THE RECEIPT"))
                bad += 1
    rows.append(("receipt", "receipt.json", hashlib.sha256(raw["receipt.json"]).hexdigest(), ""))
    prior = receipt.get("previous") or "none (no earlier receipt in this folder)"
    rows.append(("receipt", "previous", str(prior), "the receipt this run replaced"))
    head = ("Group", "File", "SHA-256", "Check")
    return _table(head, rows, mono=2) + f"<p>{_e(HOW)}</p>", bad


def _extra(raw: dict[str, bytes], name: str, title: str, receipt: dict[str, object]) -> list[str]:
    if name not in raw:
        return []
    try:
        head, *rows = list(csv.reader(io.StringIO(raw[name].decode("utf-8")))) or [[]]
    except (ValueError, csv.Error) as exc:
        raise UnreadableError(f"{name} is not UTF-8 or CSV ({type(exc).__name__})") from None
    listed = receipt["outputs"]
    covered = isinstance(listed, dict) and name in listed
    note = "" if covered else ", not covered by the receipt"
    return [f"<h2>{_e(title)} ({_e(name)}{note})</h2>", _table(head, rows)]


def page(raw: dict[str, bytes]) -> bytes:
    """The page, from the run's files as read."""
    lines, totals, receipt = _parse(raw)
    claims, others = _split(lines)
    hashes, bad = _hashes(raw, receipt)
    warn = (
        f'<p class="warn">{bad} output file(s) do not match the receipt or are not in it: this '
        "page may not show the run the receipt names.</p>"
        if bad
        else ""
    )
    body = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">",
        f"<title>Gate run view</title><style>{CSS}</style></head><body>",
        "<h1>Gate run, read-only view</h1>",
        f"<p>As of {_e(receipt['as_of'])}. Run {_e(receipt['run_id'])}. "
        f"Bindline {_e(receipt.get('version', '?'))}.</p>",
        warn,
        "<h2>Headline</h2>",
        _headline(lines, claims, totals),
        "<h2>Claimed savings by quarter, BU and owner (from blocked_claims.html)</h2>",
        _table(totals[0], totals[1:], numeric=3) if totals else "<p>The plan has no claims.</p>",
        "<h2>Claims blocked or flagged, and what would clear each</h2>",
        "<p>A claim that passes is counted in the totals above, not listed here.</p>",
        _claims(claims),
        "<h2>Other rows cited, not claims: BU totals, saved-in cells, lines with no row</h2>",
        _others(others),
        "<h2>Cards cited</h2>",
        _cards(lines, receipt),
        *_extra(raw, OVERRIDDEN, "Overridden blocks", receipt),
        *_extra(raw, BRIDGE, "Capacity Bridge", receipt),
        "<h2>Receipt hashes</h2>",
        hashes,
        "</body></html>",
    ]
    return ("\n".join(b for b in body if b) + "\n").encode("utf-8")


def run(folder: Path, target: Path | None) -> int:
    """`bindline view`: write the page; returns the exit code."""
    target = target or folder / "view.html"
    if _is_run_file(target, folder):
        sys.stdout.write(f"REFUSE view: --page must not overwrite a run file: {target}\n")
        return EXIT["unwritable"]
    if target.is_symlink():  # writing through it would overwrite whatever it points at
        sys.stdout.write(f"REFUSE view: --page must not be a symlink: {target}\n")
        return EXIT["unwritable"]
    try:
        data = page(_read(folder))
    except UnreadableError as exc:
        sys.stdout.write(f"REFUSE view: {exc}; nothing written\n")
        return EXIT["incomplete"]
    if problem := _write(target, data):
        sys.stdout.write(f"REFUSE view: cannot write {target} ({problem})\n")
        return EXIT["unwritable"]
    sys.stdout.write(f"view written to {target}\n")
    return EXIT["written"]


def _is_run_file(target: Path, folder: Path) -> bool:
    """`target` is one of the run's files: by resolved path, so a symlinked folder cannot hide one,
    and, when both exist, by device and inode (`samefile`), so a case-insensitive filesystem's
    RECEIPT.JSON is receipt.json."""
    files = [folder / n for n in (*OUTPUTS, OVERRIDDEN, BRIDGE)]
    if target.resolve() in {f.resolve() for f in files}:
        return True
    try:
        return target.exists() and any(f.exists() and target.samefile(f) for f in files)
    except OSError:
        return True  # cannot tell, so refuse


def _write(target: Path, data: bytes) -> str:
    """Create a temp file beside `target` exclusively (`xb`), named from the page's SHA-256, so it
    gets the mode of any new file under the user's umask; write it, close it, then rename it onto
    `target`, so a symlink planted there after the check is replaced, never followed. A file or
    link already at the temp name is refused, never followed or removed. "" or the reason it
    cannot."""
    temp = target.parent / f".{target.name}.{hashlib.sha256(data).hexdigest()[:16]}.tmp"
    try:
        handle = temp.open("xb")
    except FileExistsError:  # not ours (or left by an interrupted run): leave it, and name it
        return f"FileExistsError: {temp} exists; remove it if no other view is running"
    except OSError as exc:
        return type(exc).__name__
    try:
        with handle:
            handle.write(data)
        temp.replace(target)
    except OSError as exc:
        temp.unlink(missing_ok=True)
        return type(exc).__name__
    # A Ctrl-C between create and rename leaves no temp behind; a SIGKILL still can, and the
    # refusal above then names the file.
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return ""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path, help="a gate run's --out folder")
    parser.add_argument("--page", type=Path, help="where to write the page (FOLDER/view.html)")
    parser.epilog = "Exit codes: 0 written, 40 incomplete or unreadable run, 41 cannot write."
