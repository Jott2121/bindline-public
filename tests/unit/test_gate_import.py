"""Tests for `bindline import` (src/bindline/gate/xlsx.py), IDs GX-06..GX-10 (design G-4, 2b).

Every workbook is built here from synthetic values; no T5 or T6 seed.
"""

import io
import zipfile
from pathlib import Path

import pytest

from bindline.cli import main
from bindline.gate.plan import PlanRefused, parse_plan
from bindline.gate.xlsx import COLUMNS, read_sheet, template

ROOT = Path(__file__).resolve().parents[2]
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
EXPORT_MAP = """[columns]
"Row type" = "row_type"
"Business unit" = "bu"
Region = "region"
Stream = "work_stream"
Family = "job_family"
Quarter = "quarter"
People = "headcount"
Unit = "unit"
Baseline = "baseline"
Saving = "claimed_saving"
Owner = "claim_owner"
Type = "claim_type"
Cards = "card_ids"
"""


def book(
    rows: str, shared: list[str] | None = None, extra: dict[str, str | bytes] | None = None
) -> bytes:
    """The template's workbook with this sheet body, shared strings and any extra parts."""
    with zipfile.ZipFile(io.BytesIO(template())) as base:
        parts = {name: base.read(name).decode() for name in base.namelist()}
    parts["xl/worksheets/sheet1.xml"] = (
        f'<worksheet xmlns="{NS}"><sheetData>{rows}</sheetData></worksheet>'
    )
    if shared is not None:
        items = "".join(f"<si>{s}</si>" for s in shared)
        parts["xl/sharedStrings.xml"] = f'<sst xmlns="{NS}">{items}</sst>'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for name, text in (parts | (extra or {})).items():
            target.writestr(name, text)
    return out.getvalue()


def strings(*values: str) -> str:
    return "".join(f'<c t="inlineStr"><is><t>{v}</t></is></c>' for v in values)


HEADER = ("Manager", "Row type", "Business unit", "Region", "Stream", "Family", "Quarter",
          "People", "Unit", "Baseline", "Saving", "Owner", "Type", "Cards")  # fmt: skip
TOTAL = strings("J.Smith", "bu_total", "BU1", "*", "*", "*", "2027-Q1")
SHARED = ["<t>Manager</t>", "<r><t>Row </t></r><r><t>type</t></r>"]
CELL = strings("J.Smith", "cell", "BU1", "EU", "intake", "analyst", "2027-Q1")


def export_rows() -> str:
    """Header by shared strings (one in rich runs), cells without `r`, a blank row, numbers."""
    head = '<c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>' + strings(*HEADER[2:])
    nums = '<c><v>20</v></c><c t="inlineStr"><is><t>FTE</t></is></c><c><v>20</v></c>'
    total = f"{TOTAL}{nums}<c><v>3.10</v></c>"
    claim = f"{CELL}{nums}<c><v>3.10</v></c>" + strings("BU-OPS", "hours-capacity", "C-0001")
    return f'<row r="1">{head}</row><row r="2"/><row r="3">{total}</row><row r="4">{claim}</row>'


def run(tmp: Path, data: bytes, mapping: str = EXPORT_MAP) -> int:
    (tmp / "export.xlsx").write_bytes(data)
    (tmp / "map.toml").write_text(mapping, encoding="utf-8")
    args = [str(tmp / "export.xlsx"), "--map", str(tmp / "map.toml"), "--out", str(tmp / "p.csv")]
    return main(["import", *args])


def test_gx06_the_committed_template_is_the_g1_header_and_its_map_is_the_identity() -> None:
    data = (ROOT / "templates" / "plan.xlsx").read_bytes()
    assert data == template()
    assert read_sheet(data, "plan.xlsx") == [list(COLUMNS)]
    text = (ROOT / "templates" / "plan-map.toml").read_text(encoding="utf-8")
    assert all(f'{c} = "{c}"' in text for c in COLUMNS)


def test_gx07_an_export_becomes_a_plan_as_stored_with_unmapped_columns_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = book(export_rows(), shared=SHARED)
    assert run(tmp_path, data) == 0
    assert "1 unmapped export columns dropped" in capsys.readouterr().out
    text = (tmp_path / "p.csv").read_text(encoding="utf-8")
    assert "J.Smith" not in text
    head, _total, claim = text.splitlines()
    assert head.split(",") == [c for c in COLUMNS if c in EXPORT_MAP]
    assert claim.startswith("cell,BU1,EU,intake,analyst,2027-Q1,20,FTE,20,3.10,")  # not 3.1
    plan = parse_plan(text.encode())
    assert [r.row_type for r in plan.rows] == ["bu_total", "cell"]
    noisy = book(export_rows().replace("3.10", "3.1000000000000001"), shared=SHARED)
    assert run(tmp_path, noisy) == 0
    text = (tmp_path / "p.csv").read_text(encoding="utf-8")
    assert "3.1000000000000001" in text  # as stored, never through a float; the gate refuses it
    with pytest.raises(PlanRefused):
        parse_plan(text.encode())


def test_gx08_a_value_right_of_the_header_a_non_zip_or_an_empty_sheet_is_refused(
    tmp_path: Path,
) -> None:
    cases = [
        book(export_rows() + '<row r="5"><c r="Z5"><v>1</v></c></row>', shared=SHARED),
        b"not a zip",
        book(""),
    ]
    for data in cases:
        assert run(tmp_path, data) == 30
        assert not (tmp_path / "p.csv").exists()


def blank_rows() -> str:
    """The export with a blank header cell P1 and a value under it in P4."""
    rows = export_rows().replace('</row><row r="2"/>', '<c r="P1"/></row><row r="2"/>')
    return rows.replace(
        "C-0001</t></is></c></row>", 'C-0001</t></is></c><c r="P4"><v>9</v></c></row>'
    )


def test_gx09_values_under_a_blank_header_and_a_bad_out(tmp_path: Path) -> None:
    """Fable m4 and B4 on #79; m13 (never over an input) and m14 (a space is blank) on #81."""
    spaced = blank_rows().replace('<c r="P1"/>', '<c r="P1" t="inlineStr"><is><t> </t></is></c>')
    for rows in (blank_rows(), spaced):
        assert run(tmp_path, book(rows, shared=SHARED)) == 30
        assert not (tmp_path / "p.csv").exists()
    (tmp_path / "x.xlsx").write_bytes(book(export_rows(), shared=SHARED))
    (tmp_path / "m.toml").write_text(EXPORT_MAP, encoding="utf-8")
    for out in (".", str(tmp_path / "x.xlsx"), str(tmp_path / "m.toml")):
        args = [str(tmp_path / "x.xlsx"), "--map", str(tmp_path / "m.toml"), "--out", out]
        assert main(["import", *args]) == 2
    assert (tmp_path / "x.xlsx").read_bytes() == book(export_rows(), shared=SHARED)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('Region = "region"', 'Region = "area"'),  # not a G-1 column
        ('Region = "region"', 'Region = "bu"'),  # bu named twice
        ('Region = "region"', 'Region = ["region"]'),  # not a string (Fable B2 on #79)
        ('Cards = "card_ids"\n', ""),  # a required column not mapped
        ("Region =", "Territory ="),  # not a header of the sheet
        ("[columns]", "[cols]"),
        ("[columns]", "[other]\nx = 1\n[columns]"),  # Fable m17 on #81: one table only
    ],
)
def test_gx10_a_map_that_is_not_a_one_to_one_renaming_is_refused(
    tmp_path: Path, old: str, new: str
) -> None:
    data = book(export_rows(), shared=SHARED)
    assert run(tmp_path, data, EXPORT_MAP.replace(old, new)) == 30
    assert not (tmp_path / "p.csv").exists()
