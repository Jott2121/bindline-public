"""Tests for src/bindline/gate/xlsx.py's reader, IDs GX-01..GX-06 (design G-4, step 2a).

Every workbook is built here from synthetic values; no T5 or T6 seed.
"""

import io
import zipfile

import pytest

from bindline.gate.registry import InputRefused
from bindline.gate.xlsx import read_sheet

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"


def workbook(state: str = "visible") -> str:
    return (f'<workbook xmlns="{NS}" xmlns:r="{DOC}"><sheets><sheet name="p" sheetId="1" '
            f'state="{state}" r:id="rId1"/></sheets></workbook>')  # fmt: skip


def book(
    rows: str, shared: list[str] | None = None, parts: dict[str, str | bytes] | None = None
) -> bytes:
    """A minimal workbook: this sheet body, these shared strings, any part replaced."""
    files: dict[str, str | bytes] = {
        "xl/workbook.xml": workbook(),
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{RELS}"><Relationship Id="rId1" '
        f'Type="{DOC}/worksheet" Target="/xl/worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{NS}"><sheetData>{rows}</sheetData>'
        "</worksheet>",
    }
    if shared is not None:
        items = "".join(f"<si>{s}</si>" for s in shared)
        files["xl/sharedStrings.xml"] = f'<sst xmlns="{NS}">{items}</sst>'
    files |= parts or {}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for name, data in files.items():
            target.writestr(name, data)
    return out.getvalue()


def inline(*values: str) -> str:
    return "".join(f'<c t="inlineStr"><is><t>{v}</t></is></c>' for v in values)


def reasons(data: bytes) -> list[str]:
    with pytest.raises(InputRefused) as refused:
        read_sheet(data, "w.xlsx")
    return [f"{p.where} {p.reason}" for p in refused.value.problems]


def test_gx01_cells_are_read_as_stored() -> None:
    """Shared strings (with rich and phonetic runs), inline strings, numbers as text, cells
    without `r` taking the next column, columns past Z, sparse and blank rows."""
    shared = ["<t>a</t>", "<r><t>b</t></r><r><t> c</t></r><rPh><t>x</t></rPh>"]
    rows = (
        '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c>'
        + inline("d")
        + '</row><row r="2"/><row r="3"><c r="B3"><v>3.10</v></c><c><v>3.1000000000000001</v></c>'
        '<c r="AB3"><v>2E+1</v></c></row>'
    )
    assert read_sheet(book(rows, shared), "w.xlsx") == [
        ["a", "", "b c", "d"],
        ["", "3.10", "3.1000000000000001", *[""] * 24, "2E+1"],
    ]


@pytest.mark.parametrize(
    ("cell", "reason"),
    [
        (
            '<c r="A1"><f>1+1</f><v>2</v></c>',
            "A1 a formula, boolean or error cell: paste values first",
        ),
        ('<c r="A1" t="b"><v>1</v></c>', "A1 a formula, boolean or error cell: paste values first"),
        (
            '<c r="A1" t="e"><v>#REF!</v></c>',
            "A1 a formula, boolean or error cell: paste values first",
        ),
        ('<c r="A1" t="s"><v>7</v></c>', "A1 unknown shared string"),
        ('<c r="A1"><v>1</v></c><c r="A1"><v>2</v></c>', "A1 a second cell in one column"),
        ('<c r="XFD1"><v>1</v></c>', "XFD1 a cell past column 1024"),  # Fable B7 on #79
        ('<c r="XFD1" t="inlineStr"><is><t>x</t></is></c>', "XFD1 a cell past column 1024"),
        ('<c r="A1" t="s"><v>\u0661</v></c>', "A1 unknown shared string"),  # m9: not ASCII
    ],
)
def test_gx02_formula_boolean_error_unknown_string_and_repeated_cells_are_refused(
    cell: str, reason: str
) -> None:
    assert reasons(book(f'<row r="1">{cell}</row>', ["<t>x</t>"])) == [reason]


def test_gx03_a_dtd_in_any_encoding_and_a_hidden_first_sheet_are_refused() -> None:
    """Fable B1 on #79: a UTF-16 part once slipped a DTD past a byte search."""
    dtd = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE s [<!ENTITY a "cell">]>'
    body = f'<sheetData><row r="1">{inline("&a;")}</row></sheetData>'
    sheet = f'{dtd}<worksheet xmlns="{NS}">{body}</worksheet>'
    for data in (sheet.encode("utf-16"), sheet.replace("UTF-16", "UTF-8").encode()):
        assert reasons(book("", parts={"xl/worksheets/sheet1.xml": data})) == [
            " not a readable xlsx (ParseError: xl/worksheets/sheet1.xml has a DTD)"
        ]
    assert "not visible" in reasons(book("", parts={"xl/workbook.xml": workbook("veryHidden")}))[0]
    unknown = sheet.replace("UTF-16", "x-nope").replace(dtd.split("?>")[1], "")  # Fable B6
    assert "LookupError" in reasons(book("", parts={"xl/worksheets/sheet1.xml": unknown}))[0]


def test_gx04_broken_encrypted_and_repeated_zip_parts_are_refused() -> None:
    """Fable B3 and m3 on #79: refusals, never tracebacks."""
    encrypted = bytearray(book(inline("a")))
    for mark, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # set every encrypted bit
        at = encrypted.find(mark)
        while at >= 0:
            encrypted[at + offset] |= 1
            at = encrypted.find(mark, at + 1)
    repeated = io.BytesIO()
    with zipfile.ZipFile(repeated, "w") as target:
        target.writestr("xl/workbook.xml", workbook())
        with pytest.warns(UserWarning, match="Duplicate name"):
            target.writestr("xl/workbook.xml", workbook())
    for data in (bytes(encrypted), repeated.getvalue()):
        assert reasons(data) == [" repeated, encrypted or unusual zip parts"]
    truncated = book(inline("a"))[:-30]
    for data in (b"not a zip", truncated, book("", parts={"xl/workbook.xml": "<workbook/>"})):
        assert reasons(data)[0].startswith(" not a readable xlsx")


def test_gx05_a_sheet_that_pads_past_the_cell_cap_is_refused_fast() -> None:
    """Fable B7 on #79: a few KB of far-right cells once padded to gigabytes."""
    rows = "".join(f'<row r="{n}"><c r="AMJ{n}"><v>1</v></c></row>' for n in range(1, 5000))
    assert reasons(book(rows)) == [" over 5000000 cells once padded"]


def test_gx06_an_empty_styled_cell_past_column_1024_is_skipped() -> None:
    """Jeff's default, 2026-11-01: a styled-then-cleared far-right cell is not data."""
    row = '<row r="1"><c r="A1"><v>1</v></c><c r="XFD1" s="3"/><c r="XFC1" t="s"/></row>'
    assert read_sheet(book(row, ["<t>x</t>"]), "w.xlsx") == [["1"]]
