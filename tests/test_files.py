"""Tests the files the person gives are made into what Gemini can read."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from officeai_gemini import files

FILES = Path(__file__).parent / "files"

XLSX_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>"""

XLSX_WORKBOOK = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
	xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
	<sheets>
		<sheet name="Cakes" sheetId="1" r:id="rId1"/>
		<sheet name="Notes" sheetId="2" r:id="rId2"/>
	</sheets>
</workbook>"""

XLSX_RELATIONSHIPS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
	<Relationship Id="rId1" Type="worksheet" Target="worksheets/sheet1.xml"/>
	<Relationship Id="rId2" Type="worksheet" Target="/xl/worksheets/sheet2.xml"/>
</Relationships>"""

XLSX_SHARED = """<?xml version="1.0" encoding="UTF-8"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
	<si><t>Cake</t></si>
	<si><r><t>Spon</t></r><r><t>ge</t></r></si>
	<si><t>Price</t></si>
</sst>"""

XLSX_CAKES = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
	<sheetData>
		<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>2</v></c></row>
		<row r="3"><c r="A3" t="s"><v>1</v></c><c r="B3" t="b"><v>1</v></c><c r="C3"><v>30</v></c></row>
		<row r="4"><c r="A4" t="inlineStr"><is><t>Tart	of
the day</t></is></c></row>
	</sheetData>
</worksheet>"""

XLSX_NOTES = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
	<sheetData><row r="1"><c r="A1" t="str"><v>Closed Mondays</v></c></row></sheetData>
</worksheet>"""

ODS_CONTENT = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
	xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
	xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
	<office:body><office:spreadsheet>
		<table:table table:name="Prices">
			<table:table-column table:number-columns-repeated="1024"/>
			<table:table-row>
				<table:table-cell><text:p>Cake</text:p></table:table-cell>
				<table:table-cell><text:p>Price</text:p></table:table-cell>
				<table:table-cell table:number-columns-repeated="1022"/>
			</table:table-row>
			<table:table-row>
				<table:table-cell><text:p>Sponge <text:span>cake</text:span></text:p></table:table-cell>
				<table:table-cell office:value-type="float" office:value="30"><text:p>30</text:p></table:table-cell>
				<table:table-cell table:number-columns-repeated="1022"/>
			</table:table-row>
			<table:table-row table:number-rows-repeated="2">
				<table:table-cell table:number-columns-repeated="2"><text:p>Same</text:p></table:table-cell>
			</table:table-row>
			<table:table-row table:number-rows-repeated="1048570">
				<table:table-cell table:number-columns-repeated="1024"/>
			</table:table-row>
		</table:table>
	</office:spreadsheet></office:body>
</office:document-content>"""


def zipped(entries: dict[str, str]) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return data.getvalue()


def test_reads_the_end_to_end_tests_spreadsheet():
    text = files.spreadsheet_text(files.XLSX, (FILES / "Price list.xlsx").read_bytes())

    assert text == "Sheet: Prices\nProduct\tPrice\nBread\t4.50\nCake\t12.00"


def test_reads_each_sheet_of_an_xlsx():
    data = zipped(
        {
            "[Content_Types].xml": XLSX_TYPES,
            "xl/workbook.xml": XLSX_WORKBOOK,
            "xl/_rels/workbook.xml.rels": XLSX_RELATIONSHIPS,
            "xl/sharedStrings.xml": XLSX_SHARED,
            "xl/worksheets/sheet1.xml": XLSX_CAKES,
            "xl/worksheets/sheet2.xml": XLSX_NOTES,
        }
    )

    # Cells keep their columns, and an empty row is kept
    assert files.spreadsheet_text(files.XLSX, data) == (
        "Sheet: Cakes\nCake\t\tPrice\n\nSponge\tTRUE\t30\nTart of the day\n\nSheet: Notes\nClosed Mondays"
    )


def test_reads_each_sheet_of_an_ods():
    data = zipped({"mimetype": files.ODS, "content.xml": ODS_CONTENT})

    # The empty rest of the sheet is left out
    assert files.spreadsheet_text(files.ODS, data) == (
        "Sheet: Prices\nCake\tPrice\nSponge cake\t30\nSame\tSame\nSame\tSame"
    )


@pytest.mark.parametrize(
    "data",
    [
        b"not a zip",
        zipped({"xl/workbook.xml": "<workbook"}),
        zipped({"something.xml": "<a/>"}),
    ],
)
def test_a_damaged_spreadsheet_is_not_readable(data):
    with pytest.raises(files.NotReadable):
        files.spreadsheet_text(files.XLSX, data)


def test_a_spreadsheet_too_large_unpacked_is_not_readable():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("content.xml", b"\0" * (files.MAX_UNPACKED + 1))

    with pytest.raises(files.NotReadable):
        files.spreadsheet_text(files.ODS, data.getvalue())
