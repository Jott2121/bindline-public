"""Reading an Excel workbook for `bindline import` (design G-4, gate build step 2a).

`read_sheet` returns the first sheet's non-empty rows, each cell's text exactly as the workbook
stores it, never through a float. It refuses (`InputRefused`, exit 30 at the command) a formula,
boolean or error cell, an unknown shared string, two cells in one column, a hidden first sheet, an
encrypted, repeated or unusually compressed zip part, a workbook over 200 MB, a cell past column
1024, a sheet over 5,000,000 cells once its rows are padded, and any XML part with a DTD in any
encoding. Standard library only (ADR-0007): the workbook is a zip of XML parts, read
with `zipfile` and `xml.etree`, each part first checked by `expat` for a DTD. The column map, the
command and the template follow in step 2b.

`bindline import EXPORT.xlsx --map MAP.toml --out PLAN.csv` (step 2b): the map is a `[columns]`
table from an export header to a G-1 column, a one-to-one renaming refused otherwise (every target
a G-1 column, none twice, every required column named, every source a header of the sheet).
Export columns it does not name are dropped, so a column the plan must not hold (a name, say)
never reaches it; a value right of the header or under a blank header cell is refused. The import
computes nothing. `template()` writes `templates/plan.xlsx`, whose first row is the G-1 columns.
"""

import argparse
import contextlib
import csv
import io
import re
import sys
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

from bindline.cards.text import say
from bindline.gate.plan import OPTIONAL, REQUIRED
from bindline.gate.registry import InputRefused, Problem, _toml

MAX_BYTES = 200 * 1024 * 1024  # the file, and its parts uncompressed together
BROKEN = (zipfile.BadZipFile, LookupError, StopIteration, ElementTree.ParseError, expat.ExpatError,
          RuntimeError, NotImplementedError, zlib.error, EOFError, ValueError)  # fmt: skip
REF = re.compile(r"([A-Z]{1,3})(\d+)", re.ASCII)
MAX_COLUMNS = 1024  # G-1 has 18; a non-empty cell further right is refused, an empty one skipped
INDEX_DIGITS = 9  # a shared-string index longer than this is refused unread
MAX_CELLS = 5_000_000  # rows padded to their last cell, all together
COLUMNS = REQUIRED + OPTIONAL
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
EXIT = {"ok": 0, "refused": 30, "usage": 2}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(node: ElementTree.Element) -> str:
    """A shared or inline string: its `t`, or its runs' `t`s; phonetic runs are skipped."""
    parts = []
    for child in node:
        if _local(child.tag) == "t":
            parts.append(child.text or "")
        elif _local(child.tag) == "r":
            parts += [t.text or "" for t in child if _local(t.tag) == "t"]
    return "".join(parts)


def _column(ref: str) -> int:
    index = 0
    for letter in ref:
        index = index * 26 + ord(letter) - 64
    return index - 1


def _xml(book: zipfile.ZipFile, part: str) -> ElementTree.Element:
    """One XML part. A workbook part never has a DTD, so one is refused before parsing: no entity
    is ever expanded, which is what defusedxml guards (ADR-0007 keeps it out)."""
    chunks, size = [], 0
    with book.open(part) as stream:  # read in chunks: a part's declared size can lie
        while chunk := stream.read(1 << 20):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ElementTree.ParseError(f"{part} is over 200 MB")
            chunks.append(chunk)
    data, check = b"".join(chunks), expat.ParserCreate()

    def refuse(*_: object) -> None:
        raise ElementTree.ParseError(f"{part} has a DTD")

    check.StartDoctypeDeclHandler = refuse  # expat decodes as the parse below does (any encoding)
    check.EntityDeclHandler = refuse
    check.Parse(data, True)  # noqa: FBT003 - expat takes isfinal by position only
    return ElementTree.fromstring(data)  # noqa: S314 - no DTD, checked above


def _first_sheet(book: zipfile.ZipFile) -> str:
    workbook = _xml(book, "xl/workbook.xml")
    sheet = next(n for n in workbook.iter() if _local(n.tag) == "sheet")
    if sheet.get("state", "visible") != "visible":
        raise ElementTree.ParseError("the first sheet is not visible")
    rid = next(v for k, v in sheet.attrib.items() if _local(k) == "id")
    rels = _xml(book, "xl/_rels/workbook.xml.rels")
    target = next(n.get("Target", "") for n in rels if n.get("Id") == rid)
    return target.lstrip("/") if target.startswith("/") else f"xl/{target}"


def _value(cell: ElementTree.Element, strings: list[str]) -> str:
    """A cell's text as stored; ValueError for a formula, boolean, error or unknown string."""
    kind, children = cell.get("t", "n"), {_local(c.tag): c for c in cell}
    value = (children["v"].text or "") if "v" in children else ""
    if "f" in children or kind in ("b", "e", "str"):
        raise ValueError("a formula, boolean or error cell: paste values first")
    if kind == "inlineStr":
        return _text(children["is"]) if "is" in children else ""
    if kind != "s" or not value:
        return value
    if not (value.isascii() and value.isdigit() and len(value) <= INDEX_DIGITS) or int(
        value
    ) >= len(strings):
        raise ValueError("unknown shared string")
    return strings[int(value)]


def _place(column: int, value: str, values: dict[int, str]) -> tuple[bool, str]:
    """Whether a cell is kept, and its problem if any. An empty cell past MAX_COLUMNS (a styled,
    cleared cell) is skipped without one (Jeff, 2026-11-01)."""
    if column >= MAX_COLUMNS:
        return False, f"a cell past column {MAX_COLUMNS}" if value else ""
    if column in values:
        return False, "a second cell in one column"
    return True, ""


def read_sheet(data: bytes, name: str) -> list[list[str]]:
    """The first sheet's non-empty rows, each cell's text as stored."""
    problems: list[Problem] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            infos, names = book.infolist(), book.namelist()
            if sum(info.file_size for info in infos) > MAX_BYTES:
                raise InputRefused([Problem(name, "", "workbook is over 200 MB uncompressed")])
            if len(set(names)) < len(names) or any(
                i.flag_bits & 1 or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                for i in infos
            ):
                raise InputRefused([Problem(name, "", "repeated, encrypted or unusual zip parts")])
            parts = set(names)
            strings = []
            if "xl/sharedStrings.xml" in parts:
                shared = _xml(book, "xl/sharedStrings.xml")
                strings = [_text(si) for si in shared if _local(si.tag) == "si"]
            sheet = _xml(book, _first_sheet(book))
    except BROKEN as exc:
        reason = f"not a readable xlsx ({type(exc).__name__}: {exc})"
        raise InputRefused([Problem(name, "", reason)]) from None
    rows, cells = [], 0
    body = [n for n in sheet if _local(n.tag) == "sheetData"]  # rows elsewhere are not cells
    for row in (n for data in body for n in data if _local(n.tag) == "row"):
        values: dict[int, str] = {}
        column = -1
        for position, cell in enumerate(c for c in row if _local(c.tag) == "c"):
            match = REF.fullmatch(cell.get("r", ""))
            column = _column(match.group(1)) if match else column + 1  # ECMA-376: the next column
            where = cell.get("r") or f"row {row.get('r')} cell {position + 1}"
            try:
                value = _value(cell, strings)
            except ValueError as exc:
                problems.append(Problem(name, where, str(exc)))
                continue
            keep, reason = _place(column, value, values)
            if reason:
                problems.append(Problem(name, where, reason))
            if keep:
                values[column] = value
        if any(values.values()):
            width = max(values) + 1
            cells += width
            if cells > MAX_CELLS:
                raise InputRefused([Problem(name, "", f"over {MAX_CELLS} cells once padded")])
            rows.append([values.get(i, "") for i in range(width)])
    if problems:
        raise InputRefused(problems)
    return rows


def _mapping(path: Path, header: list[str]) -> dict[str, str]:
    """The map's `[columns]` table, checked against G-1 and the sheet's header."""
    whole = _toml(path)
    table = whole.get("columns")
    if not isinstance(table, dict) or not table or set(whole) != {"columns"}:
        raise InputRefused([Problem(path.name, "", "needs one non-empty [columns] table only")])
    problems = [
        Problem(path.name, str(k), "target must be a G-1 column")
        for k, v in table.items()
        if not isinstance(v, str) or v not in COLUMNS
    ]
    problems += [Problem(path.name, repr(k), "source is blank") for k in table if not k.strip()]
    if problems:
        raise InputRefused(problems)
    targets = list(table.values())
    problems += [Problem(path.name, t, "target named twice") for t in set(targets)
                 if targets.count(t) > 1]  # fmt: skip
    problems += [Problem(path.name, c, "required column not mapped") for c in REQUIRED
                 if c not in targets]  # fmt: skip
    problems += [Problem(path.name, s, "source is not a header of the sheet") for s in table
                 if header.count(s) != 1]  # fmt: skip
    if problems:
        raise InputRefused(problems)
    return {str(k): str(v) for k, v in table.items()}


def to_plan(data: bytes, name: str, map_path: Path) -> tuple[bytes, int]:
    """The plan CSV and the number of dropped export columns."""
    rows = read_sheet(data, name)
    if not rows:
        raise InputRefused([Problem(name, "", "the first sheet is empty")])
    header, body = rows[0], rows[1:]
    mapping = _mapping(map_path, header)
    blank = [i for i, h in enumerate(header) if not h.strip()]
    wide = [Problem(name, f"data row {n + 1}", "a value right of the header or under a blank one")
            for n, row in enumerate(body)
            if any(row[len(header):]) or any(i < len(row) and row[i] for i in blank)]  # fmt: skip
    if wide:
        raise InputRefused(wide)
    order = [c for c in COLUMNS if c in mapping.values()]
    source = {target: header.index(src) for src, target in mapping.items()}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(order)
    for row in body:
        writer.writerow([row[source[c]] if source[c] < len(row) else "" for c in order])
    return out.getvalue().encode("utf-8"), len(
        [h for h in header if h.strip() and h not in mapping]
    )


def run(export: Path, map_path: Path, out: Path) -> int:
    """`bindline import`: writes the plan CSV, or nothing; returns the exit code."""
    if not out.name or out.resolve() in (export.resolve(), map_path.resolve()):
        sys.stdout.write(say(f"usage: --out {out} must name a new file, not an input"))
        return EXIT["usage"]
    try:
        if export.stat().st_size > MAX_BYTES:
            raise InputRefused([Problem(export.name, "", "file is over 200 MB")])
        plan, dropped = to_plan(export.read_bytes(), export.name, map_path)
    except InputRefused as refused:
        sys.stdout.write(f"{refused}\n")
        return EXIT["refused"]
    except OSError as exc:
        sys.stdout.write(
            say(f"REFUSE {exc.filename or export}: cannot read ({type(exc).__name__})")
        )
        return EXIT["refused"]
    staged = out.with_name(f".{out.name}.tmp")
    try:
        staged.write_bytes(plan)
        staged.replace(out)
    except OSError as exc:
        with contextlib.suppress(OSError):
            staged.unlink()
        sys.stdout.write(say(f"usage: cannot write --out {out} ({type(exc).__name__})"))
        return EXIT["usage"]
    sys.stdout.write(say(f"wrote {out}; {dropped} unmapped export columns dropped"))
    return EXIT["ok"]


def template() -> bytes:
    """`templates/plan.xlsx`: one sheet, `plan`, whose first row is the G-1 columns."""
    cells = "".join(f'<c r="{chr(65 + i)}1" t="inlineStr"><is><t>{c}</t></is></c>'
                    for i, c in enumerate(COLUMNS))  # fmt: skip
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    parts = {
        "[Content_Types].xml": f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
        f'content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-'
        f'package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{kind}.sheet.main+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{kind}.worksheet+xml"/>'
        "</Types>",
        "_rels/.rels": f'<Relationships xmlns="{RELS}"><Relationship Id="rId1" '
        f'Type="{DOC}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{MAIN}" xmlns:r="{DOC}"><sheets>'
        '<sheet name="plan" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{RELS}"><Relationship Id="rId1" '
        f'Type="{DOC}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{MAIN}"><sheetData><row r="1">{cells}'
        "</row></sheetData></worksheet>",
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as book:
        for part, xml in parts.items():
            book.writestr(zipfile.ZipInfo(part, (1980, 1, 1, 0, 0, 0)), head + xml)
    return out.getvalue()


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("export", type=Path, help="the Excel export (.xlsx)")
    parser.add_argument("--map", required=True, type=Path, help="TOML [columns] map onto G-1")
    parser.add_argument("--out", required=True, type=Path, help="the plan CSV to write")
