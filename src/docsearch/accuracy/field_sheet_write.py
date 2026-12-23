"""Writes the owner's field check sheet (M15-T03): Documents, Fields and Help sheets.

Every cell has the text format, so a leading zero stays and a date is not turned around. A text
that starts with ``=``, ``+``, ``-`` or ``@`` is stored as text. Control characters become spaces
and an "As written" text longer than an Excel cell is cut. The owner gets dropdowns for the
marks, frozen header rows and wrapped passages. ``write_sheet`` never overwrites an existing
file: that file is the owner's work.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from docsearch.accuracy.field_sheet_model import (
    DOCUMENT_HEADERS,
    DOCUMENTS_SHEET,
    FIELD_HEADERS,
    FIELDS_SHEET,
    HELP_SHEET,
    MAX_CELL_CHARS,
    PARTY_FIELDS,
    TEXT_FORMAT,
    FieldSheetError,
    SheetDocument,
    clean_text,
    format_value,
    formula_safe,
)
from docsearch.domain.document_fields import DocumentField

HELP_LINES: tuple[str, ...] = (
    "Cách dùng: đánh dấu Checked = yes khi xong một tài liệu; chỉ tài liệu yes được tính.",
    "How to use: set Checked = yes when a document is done; only yes documents are scored.",
    "Right? = yes: giá trị đã đọc đúng. Right? = no và Correct value trống: không có trường này.",
    "Right? = yes: the value read is right. Right? = no, Correct value empty: field not in file.",
    "Correct value: nhập giá trị đúng. Ngày DD/MM/YYYY; số tiền 1.250.000 hoặc 12500.00.",
    "Correct value: enter the right value. Dates DD/MM/YYYY; amounts 1.250.000 or 12500.00.",
    "Ô Read value và As written là dữ liệu so sánh; không cần sửa.",
    "Read value and As written are data for comparison; no need to change them.",
)
YES_NO: str = '"yes,no"'
DOC_TYPES: str = '"contract,invoice,other"'
DOCUMENT_WIDTHS: dict[str, int] = {"A": 48, "B": 10, "C": 12, "D": 10}
FIELD_WIDTHS: dict[str, int] = {
    "A": 48,
    "B": 22,
    "C": 8,
    "D": 8,
    "E": 44,
    "F": 30,
    "G": 10,
    "H": 30,
}
WRAPPED_FIELD_COLUMNS: tuple[int, ...] = (5, 6, 8)


def _put(sheet: Worksheet, row: int, column: int, text: str | None, *, wrap: bool = False) -> None:
    """One text cell. Control characters become spaces; a formula-like text stays text."""
    cell = sheet.cell(row=row, column=column)
    cell.number_format = TEXT_FORMAT
    if wrap:
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    if not text:
        return
    cell.value = clean_text(text)
    if formula_safe(text):
        cell.data_type = "s"


def _header(sheet: Worksheet, headers: Sequence[str]) -> None:
    for column, title in enumerate(headers, start=1):
        _put(sheet, 1, column, title)
        sheet.cell(row=1, column=column).font = Font(bold=True)
    sheet.freeze_panes = "A2"


def _document_row(document: SheetDocument) -> list[str]:
    doc_type = "" if document.record is None else str(document.record.doc_type)
    return [document.file, str(document.source), doc_type, ""]


def _keys(document: SheetDocument, names: Sequence[str]) -> list[tuple[str, int]]:
    """Rows of one file: each name at index 0, party fields at 0 and 1, every record field."""
    keys = {(name, 0) for name in names}
    keys |= {(party, index) for party in PARTY_FIELDS for index in (0, 1)}
    if document.record is not None:
        keys |= {item.read.key for item in document.record.fields}
    rank = {name: position for position, name in enumerate(names)}
    return sorted(keys, key=lambda key: (rank.get(key[0], len(rank)), key[0], key[1]))


def _read_cells(item: DocumentField | None, name: str) -> tuple[str, str, str]:
    """Page, as written and read value of one record field; blank when it is missing.

    The passage is cut to the cell limit; a read value that does not fit is an error that
    names only the field.
    """
    if item is None:
        return "", "", ""
    read = clean_text(format_value(item.read.value))
    if len(read) > MAX_CELL_CHARS:
        raise FieldSheetError(f"read value of field {name} is longer than one Excel cell")
    raw = clean_text(item.read.raw)[:MAX_CELL_CHARS]
    return str(item.read.page), raw, read


def _field_rows(document: SheetDocument, names: Sequence[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for name, index in _keys(document, names):
        item = None if document.record is None else document.record.get(name, index)
        page, raw, read = _read_cells(item, name)
        rows.append([document.file, name, str(index), page, raw, read, "", ""])
    return rows


def _write_rows(sheet: Worksheet, rows: Iterable[Sequence[str]], *, wrap: bool = False) -> int:
    """Write the rows from row 2 on; return the last row number written (1 when none)."""
    last = 1
    for row_number, values in enumerate(rows, start=2):
        for column, value in enumerate(values, start=1):
            _put(sheet, row_number, column, value, wrap=wrap and column in WRAPPED_FIELD_COLUMNS)
        last = row_number
    return last


def _dropdown(sheet: Worksheet, column: str, options: str, last: int) -> None:
    """A list dropdown on the data rows of one column; nothing when there are no rows."""
    if last < 2:
        return
    validation = DataValidation(type="list", formula1=options, allow_blank=True)
    validation.showErrorMessage = True
    validation.add(f"{column}2:{column}{last}")
    sheet.add_data_validation(validation)


def _widths(sheet: Worksheet, widths: dict[str, int]) -> None:
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width


def _write_help(sheet: Worksheet) -> None:
    for row_number, line in enumerate(HELP_LINES, start=1):
        _put(sheet, row_number, 1, line)
    sheet.column_dimensions["A"].width = 110


def _fields_for(documents: list[SheetDocument], names: Sequence[str]) -> Iterable[list[str]]:
    for document in documents:
        yield from _field_rows(document, names)


def _fill_documents(sheet: Worksheet, items: list[SheetDocument]) -> None:
    _header(sheet, DOCUMENT_HEADERS)
    last = _write_rows(sheet, (_document_row(item) for item in items))
    _dropdown(sheet, "C", DOC_TYPES, last)
    _dropdown(sheet, "D", YES_NO, last)
    _widths(sheet, DOCUMENT_WIDTHS)


def _fill_fields(sheet: Worksheet, items: list[SheetDocument], names: Sequence[str]) -> None:
    _header(sheet, FIELD_HEADERS)
    last = _write_rows(sheet, _fields_for(items, names), wrap=True)
    _dropdown(sheet, "G", YES_NO, last)
    _widths(sheet, FIELD_WIDTHS)


def write_sheet(target: Path, documents: Iterable[SheetDocument], names: Sequence[str]) -> int:
    """Write the check sheet to ``target`` and return the number of documents written.

    ``names`` are the field names that get one row each for index 0. Party fields get index 0
    and 1; every further field of a record gets its own row. Raises ``FieldSheetError`` when
    ``target`` already exists.
    """
    if target.exists():
        raise FieldSheetError("the check sheet already exists and is never overwritten")
    items = list(documents)
    workbook = Workbook()
    docs_sheet = workbook.active
    if docs_sheet is None:
        raise FieldSheetError("the workbook has no active sheet")
    docs_sheet.title = DOCUMENTS_SHEET
    _fill_documents(docs_sheet, items)
    _fill_fields(workbook.create_sheet(FIELDS_SHEET), items, names)
    _write_help(workbook.create_sheet(HELP_SHEET))
    workbook.save(target)
    return len(items)
