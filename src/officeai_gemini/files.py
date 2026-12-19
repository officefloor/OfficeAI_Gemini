"""Files the person gives, as Gemini can take them.

Gemini reads a PDF itself, but not a spreadsheet, so a spreadsheet is given
as the text of each sheet, its cells split by tabs. Only Python's own library
is used, so the image needs nothing more.
"""

from __future__ import annotations

import io
import re
import zipfile
from xml.etree import ElementTree

PDF = "application/pdf"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ODS = "application/vnd.oasis.opendocument.spreadsheet"

# Kinds Gemini is given as the file itself
ATTACHED = {PDF}

# Kinds made into text here
SPREADSHEETS = {XLSX, ODS}

# A spreadsheet is a zip, so its parts are limited as they are unpacked
MAX_UNPACKED = 50 * 1024 * 1024

# A row or cell repeated more than this is the empty rest of the sheet
MAX_REPEATED = 1000

NOT_READ = (
    "This kind of file can not be read here. Ask the person to give it as a PDF,"
    " or a spreadsheet as .xlsx or .csv."
)

_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RELATIONSHIPS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PACKAGE = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


class NotReadable(Exception):
    """The file is not the kind it says, or is damaged."""


def spreadsheet_text(kind: str, data: bytes) -> str:
    """The text of each sheet of a spreadsheet, its cells split by tabs."""

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_UNPACKED:
                raise NotReadable()
            sheets = _xlsx(archive) if kind == XLSX else _ods(archive)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, ValueError) as error:
        raise NotReadable() from error

    written: list[str] = []
    for name, rows in sheets:
        while rows and not any(rows[-1]):
            rows.pop()
        lines = ["\t".join(_trimmed(row)) for row in rows]
        written.append(f"Sheet: {name}\n" + "\n".join(lines))
    return "\n\n".join(written)


def _trimmed(row: list[str]) -> list[str]:
    end = len(row)
    while end and not row[end - 1]:
        end -= 1
    return [cell.replace("\t", " ").replace("\n", " ") for cell in row[:end]]


def _xlsx(archive: zipfile.ZipFile) -> list[tuple[str, list[list[str]]]]:
    shared = _shared_strings(archive)
    targets = {
        relationship.get("Id"): relationship.get("Target", "")
        for relationship in _xml(archive, "xl/_rels/workbook.xml.rels").iter(f"{_PACKAGE}Relationship")
    }
    sheets = []
    for sheet in _xml(archive, "xl/workbook.xml").iter(f"{_MAIN}sheet"):
        target = targets.get(sheet.get(f"{_RELATIONSHIPS}id"), "")
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        sheets.append((sheet.get("name", ""), _xlsx_rows(_xml(archive, path), shared)))
    return sheets


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    return [
        "".join(text.text or "" for text in item.iter(f"{_MAIN}t"))
        for item in _xml(archive, "xl/sharedStrings.xml").iter(f"{_MAIN}si")
    ]


def _xlsx_rows(sheet: ElementTree.Element, shared: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in sheet.iter(f"{_MAIN}row"):
        number = int(row.get("r") or len(rows) + 1)
        # A gap of empty rows is kept, but not the empty rest of a sheet
        while len(rows) < min(number - 1, len(rows) + MAX_REPEATED):
            rows.append([])
        cells: list[str] = []
        for cell in row.iter(f"{_MAIN}c"):
            column = _column(cell.get("r")) if cell.get("r") else len(cells)
            while len(cells) < column:
                cells.append("")
            cells.append(_xlsx_value(cell, shared))
        rows.append(cells)
    return rows


def _column(reference: str | None) -> int:
    letters = re.match(r"[A-Z]+", reference or "")
    if letters is None:
        raise ValueError("No column")
    column = 0
    for letter in letters.group(0):
        column = column * 26 + ord(letter) - ord("A") + 1
    return column - 1


def _xlsx_value(cell: ElementTree.Element, shared: list[str]) -> str:
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(text.text or "" for text in cell.iter(f"{_MAIN}t"))
    value = cell.find(f"{_MAIN}v")
    text = value.text if value is not None and value.text else ""
    if kind == "s" and text:
        index = int(text)
        return shared[index] if index < len(shared) else ""
    if kind == "b":
        return "TRUE" if text == "1" else "FALSE"
    return text


def _ods(archive: zipfile.ZipFile) -> list[tuple[str, list[list[str]]]]:
    sheets = []
    for table in _xml(archive, "content.xml").iter(f"{_TABLE}table"):
        rows: list[list[str]] = []
        for row in table.iter(f"{_TABLE}table-row"):
            cells: list[str] = []
            for cell in row:
                if cell.tag not in (f"{_TABLE}table-cell", f"{_TABLE}covered-table-cell"):
                    continue
                text = "\n".join("".join(paragraph.itertext()) for paragraph in cell.iter(f"{_TEXT}p"))
                cells.extend([text] * _repeated(cell, "number-columns-repeated", text))
            repeated = _repeated(row, "number-rows-repeated", "".join(cells))
            rows.extend([list(cells) for _ in range(repeated)])
        sheets.append((table.get(f"{_TABLE}name", ""), rows))
    return sheets


def _repeated(element: ElementTree.Element, attribute: str, text: str) -> int:
    repeated = int(element.get(f"{_TABLE}{attribute}", "1"))
    # The empty rest of a sheet is written as one cell or row repeated many times
    return min(repeated, 1 if not text else MAX_REPEATED)


def _xml(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    return ElementTree.fromstring(archive.read(name))
