"""Reads the owner's field check sheet (M15-T03) into expected documents.

Only documents with ``Checked = yes`` are read. For each field row of such a document:
``Right? = yes`` means the read value is expected; a filled ``Correct value`` is expected; ``no``
with an empty correct value means the field is not in the document; a blank row means the same.
A read value with no mark is an error. Every error names the sheet, row and column, never the
content of the cell. The group of every document is ``real``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from docsearch.accuracy.field_eval import ExpectedDocument, ExpectedField
from docsearch.accuracy.field_sheet_model import (
    CURRENCY_FIELD,
    DOCUMENT_HEADERS,
    DOCUMENTS_SHEET,
    FIELD_HEADERS,
    FIELDS_SHEET,
    REAL_GROUP,
    FieldSheetError,
    parse_value,
    sheet_error,
)
from docsearch.domain.document_fields import DocumentType, RecordSource

_NAME = re.compile(r"[a-z][a-z0-9_]*")
YES: str = "yes"
NO: str = "no"
OTHER: str = "other"


@dataclass(frozen=True, slots=True)
class _Doc:
    row: int
    file: str
    source: RecordSource
    type_text: str
    checked: bool


@dataclass(frozen=True, slots=True)
class _Row:
    row: int
    file: str
    name: str
    index: int
    read: str
    right: bool | None
    correct: str


def _cell_text(value: object) -> str:
    """Text of one cell. Excel may have turned a number or a date into a non-text value."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return repr(value)
    return str(value).strip()


def _open(path: Path) -> Workbook:
    try:
        return load_workbook(path)
    except (InvalidFileException, BadZipFile, OSError):
        raise FieldSheetError("the check sheet cannot be opened") from None


def _sheet(workbook: Workbook, name: str) -> Worksheet:
    if name not in workbook.sheetnames:
        raise FieldSheetError(f"sheet {name} is missing")
    return workbook[name]


def _check_header(sheet: Worksheet, name: str, headers: tuple[str, ...]) -> None:
    first = next(sheet.iter_rows(min_row=1, max_row=1, max_col=len(headers), values_only=True))
    for value, title in zip(first, headers, strict=True):
        if _cell_text(value) != title:
            raise sheet_error(name, 1, title, "header is not as expected")


def _table(
    workbook: Workbook, name: str, headers: tuple[str, ...]
) -> Iterable[tuple[int, list[str]]]:
    """Non-blank rows of a sheet as ``(row number, texts)``; the header is checked first."""
    sheet = _sheet(workbook, name)
    _check_header(sheet, name, headers)
    for row_number, cells in enumerate(
        sheet.iter_rows(min_row=2, max_col=len(headers), values_only=True), start=2
    ):
        texts = [_cell_text(value) for value in cells]
        if any(texts):
            yield row_number, texts


def _yes_no(text: str, row: int, column: str) -> bool:
    value = text.casefold()
    if value in ("", NO):
        return False
    if value == YES:
        return True
    raise sheet_error(DOCUMENTS_SHEET, row, column, "expected yes or no")


def _document(row: int, texts: list[str]) -> _Doc:
    file, source_text, type_text, checked_text = texts
    if not file:
        raise sheet_error(DOCUMENTS_SHEET, row, "File", "file is missing")
    try:
        source = RecordSource(source_text.casefold())
    except ValueError:
        raise sheet_error(DOCUMENTS_SHEET, row, "Source", "expected text, scan or word") from None
    checked = _yes_no(checked_text, row, "Checked")
    return _Doc(row, file, source, type_text.casefold(), checked)


def _read_documents(workbook: Workbook) -> list[_Doc]:
    docs: list[_Doc] = []
    seen: set[str] = set()
    for row, texts in _table(workbook, DOCUMENTS_SHEET, DOCUMENT_HEADERS):
        doc = _document(row, texts)
        if doc.file in seen:
            raise sheet_error(DOCUMENTS_SHEET, row, "File", "file is listed twice")
        seen.add(doc.file)
        docs.append(doc)
    return docs


def _right(row: int, text: str) -> bool | None:
    value = text.casefold()
    if not value:
        return None
    if value == YES:
        return True
    if value == NO:
        return False
    raise sheet_error(FIELDS_SHEET, row, "Right?", "expected yes or no")


def _index(row: int, text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise sheet_error(FIELDS_SHEET, row, "Index", "not a whole number") from None
    if value < 0:
        raise sheet_error(FIELDS_SHEET, row, "Index", "negative index")
    return value


def _field_row(row: int, texts: list[str]) -> _Row:
    file, name, index_text, _page, _as_written, read, right_text, correct = texts
    if not file:
        raise sheet_error(FIELDS_SHEET, row, "File", "file is missing")
    if not _NAME.fullmatch(name):
        raise sheet_error(FIELDS_SHEET, row, "Field", "not a lower snake case name")
    return _Row(row, file, name, _index(row, index_text), read, _right(row, right_text), correct)


def _read_field_rows(workbook: Workbook, docs: dict[str, _Doc]) -> list[_Row]:
    """Field rows of the checked documents; rows of unchecked documents are ignored."""
    rows: list[_Row] = []
    seen: set[tuple[str, str, int]] = set()
    for row_number, texts in _table(workbook, FIELDS_SHEET, FIELD_HEADERS):
        item = _field_row(row_number, texts)
        doc = docs.get(item.file)
        if doc is None:
            raise sheet_error(
                FIELDS_SHEET, row_number, "File", "file is not listed in the documents sheet"
            )
        if not doc.checked:
            continue
        key = (item.file, item.name, item.index)
        if key in seen:
            raise sheet_error(FIELDS_SHEET, row_number, "Field", "field is listed twice")
        seen.add(key)
        rows.append(item)
    return rows


def _expected_cell(item: _Row) -> tuple[str, str] | None:
    """The text that is expected for one row and the column it came from; None when absent."""
    if item.correct:
        if item.right is True:
            raise sheet_error(
                FIELDS_SHEET,
                item.row,
                "Correct value",
                "Right? is yes and a correct value is given",
            )
        return item.correct, "Correct value"
    if item.right is True:
        if not item.read:
            raise sheet_error(
                FIELDS_SHEET, item.row, "Read value", "Right? is yes but no value was read"
            )
        return item.read, "Read value"
    if item.right is None and item.read:
        raise sheet_error(FIELDS_SHEET, item.row, "Right?", "a read value needs a Right? mark")
    return None


def _expected_fields(rows: list[_Row]) -> dict[str, list[ExpectedField]]:
    """Typed expected fields per file. Amounts use the currency of the same file."""
    cells = [(item, cell) for item in rows if (cell := _expected_cell(item)) is not None]
    currency = {
        item.file: cell[0].strip()
        for item, cell in cells
        if item.name == CURRENCY_FIELD and item.index == 0
    }
    by_file: dict[str, list[ExpectedField]] = {}
    for item, (text, column) in cells:
        try:
            value = parse_value(item.name, text, currency.get(item.file))
        except ValueError as exc:
            raise sheet_error(FIELDS_SHEET, item.row, column, str(exc)) from None
        by_file.setdefault(item.file, []).append(ExpectedField(item.name, value, item.index))
    return by_file


def _doc_type(doc: _Doc) -> DocumentType | None:
    if doc.type_text == OTHER:
        return None
    if not doc.type_text:
        raise sheet_error(DOCUMENTS_SHEET, doc.row, "Type", "missing for a checked document")
    try:
        return DocumentType(doc.type_text)
    except ValueError:
        raise sheet_error(
            DOCUMENTS_SHEET, doc.row, "Type", "expected contract, invoice or other"
        ) from None


def _assemble(
    docs: list[_Doc], fields: dict[str, list[ExpectedField]]
) -> tuple[tuple[str, ExpectedDocument], ...]:
    result: list[tuple[str, ExpectedDocument]] = []
    for doc in docs:
        if not doc.checked:
            continue
        doc_type = _doc_type(doc)
        found = tuple(fields.get(doc.file, ()))
        if doc_type is None and found:
            raise sheet_error(
                DOCUMENTS_SHEET, doc.row, "Type", "type is other but a field is given"
            )
        result.append((doc.file, ExpectedDocument(doc_type, doc.source, REAL_GROUP, found)))
    return tuple(result)


def read_sheet(path: Path) -> tuple[tuple[str, ExpectedDocument], ...]:
    """Expected documents of the checked rows of the sheet, in the sheet's order.

    Returns ``(file, ExpectedDocument)`` pairs. Raises ``FieldSheetError`` with the place of the
    first bad cell; the content of the cell is never part of the message.
    """
    workbook = _open(path)
    try:
        docs = _read_documents(workbook)
        rows = _read_field_rows(workbook, {doc.file: doc for doc in docs})
    finally:
        workbook.close()
    return _assemble(docs, _expected_fields(rows))
