"""Shared helpers for the owner's field check sheet tests (M15-T03). Fictional data only."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from docsearch.accuracy.field_eval import ExpectedDocument
from docsearch.accuracy.field_sheet import SheetDocument, read_sheet, write_sheet
from docsearch.domain.document_fields import DocumentRecord, DocumentType, FieldValue, RecordSource
from tests.accuracy.field_support import read, record

FILE = "synthetic/contract_a.pdf"
OTHER_FILE = "synthetic/contract_b.pdf"
NAMES = (
    "contract_number",
    "signing_date",
    "party_name",
    "party_tax_code",
    "currency",
    "contract_value",
)
FieldMap = dict[tuple[str, int], FieldValue]


def filled_record() -> DocumentRecord:
    return record(
        DocumentType.CONTRACT,
        read("contract_number", "HD-2026-001"),
        read("signing_date", date(2026, 3, 1)),
        read("party_tax_code", "0100000001"),
        read("party_name", "=Công ty Ví Dụ"),
        read("currency", "VND"),
        read("contract_value", Decimal("1250000")),
    )


def find_row(sheet: Worksheet, file: str, name: str, index: int) -> int:
    for row in range(2, sheet.max_row + 1):
        if (
            sheet.cell(row=row, column=1).value == file
            and sheet.cell(row=row, column=2).value == name
            and str(sheet.cell(row=row, column=3).value) == str(index)
        ):
            return row
    raise AssertionError("row of a synthetic field is missing")


def set_document(path: Path, file: str, doc_type: str, checked: str) -> None:
    workbook = load_workbook(path)
    sheet = workbook["Documents"]
    row = next(r for r in range(2, sheet.max_row + 1) if sheet.cell(r, 1).value == file)
    sheet.cell(row=row, column=3).value = doc_type
    sheet.cell(row=row, column=4).value = checked
    workbook.save(path)


def set_field(
    path: Path,
    file: str,
    name: str,
    index: int = 0,
    *,
    read_value: str | None = None,
    right: str | None = None,
    correct: str | None = None,
) -> None:
    workbook = load_workbook(path)
    sheet = workbook["Fields"]
    row = find_row(sheet, file, name, index)
    for column, value in ((6, read_value), (7, right), (8, correct)):
        if value is not None:
            sheet.cell(row=row, column=column).value = value
    workbook.save(path)


def sheet_with_docs(tmp_path: Path, *docs: SheetDocument) -> Path:
    target = tmp_path / "fields.xlsx"
    write_sheet(target, docs, NAMES)
    return target


def single(tmp_path: Path, currency: str = "VND") -> Path:
    """One checked contract with no record; the currency row is set to ``currency``."""
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, None))
    set_document(target, FILE, "contract", "yes")
    set_field(target, FILE, "currency", read_value=currency, right="yes")
    return target


def read_one(path: Path) -> FieldMap:
    documents = dict(read_sheet(path))
    return {(item.name, item.index): item.value for item in documents[FILE].fields}


def expected_of(path: Path) -> ExpectedDocument:
    return dict(read_sheet(path))[FILE]
