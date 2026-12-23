"""The contract Excel export: sheets, typed cells, text safety, row counts, refusals (M15-T09).

The tuning set is indexed once per module (the same synthetic set as the service tests). The
expected cell values come from the sidecar truth files; the rows are matched to their contracts
by the file path each row carries.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_fields import FieldState
from docsearch.index.db import IndexConnection
from docsearch.services.contract_export import (
    CELL_LIMIT,
    CONTRACT_HEADERS,
    FIELD_HEADERS,
)
from docsearch.services.contracts import ContractService
from docsearch.services.export import TargetExistsError
from tests.support.contract_index import (
    KnownContract,
    answer_field,
    index_contracts,
    settled_record_ids,
    truth_copy_counts,
)
from tests.support.invoice_index import Connect, migrated_connector

ALL = ContractQuery(limit=1000)
PATH_COLUMN = 12  # the File column: after the Copies column (M15-T22) it moved from 11 to 12
COPIES_COLUMN = 10
TITLE_COLUMN = 2


@pytest.fixture(scope="module")
def work(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("contract_export")


@pytest.fixture(scope="module")
def db(work: Path) -> Path:
    return work / "index.db"


@pytest.fixture(scope="module")
def connect(db: Path) -> Connect:
    return migrated_connector(db)


@pytest.fixture(scope="module")
def known(work: Path, connect: Connect) -> tuple[KnownContract, ...]:
    return index_contracts(work / "docs", connect)


@pytest.fixture(scope="module")
def service(connect: Connect) -> ContractService:
    return ContractService(connect, index_exists=lambda: True)


@pytest.fixture
def scratch(db: Path, known: tuple[KnownContract, ...], tmp_path: Path) -> Connect:
    """A copy of the indexed set that one test may change."""
    target = tmp_path / "scratch.db"
    shutil.copyfile(db, target)
    return migrated_connector(target)


def _sheet_rows(path: Path, sheet: str) -> list[tuple[Any, ...]]:
    """Every row of ``sheet`` including the header, as plain values."""
    book = load_workbook(path, read_only=True)
    try:
        return [tuple(row) for row in book[sheet].iter_rows(values_only=True)]
    finally:
        book.close()


def _contract_rows(path: Path) -> dict[str, tuple[Any, ...]]:
    """The Contracts rows keyed by the file path in their last column."""
    rows = _sheet_rows(path, "Contracts")[1:]
    return {str(row[PATH_COLUMN]): row for row in rows}


def _field_rows(path: Path) -> list[tuple[Any, ...]]:
    return _sheet_rows(path, "Fields")[1:]


def test_sheets_and_headers(service: ContractService, tmp_path: Path) -> None:
    target = tmp_path / "contracts.xlsx"

    written = service.export_xlsx(ALL, target)

    assert written == service.list(ALL).total
    book = load_workbook(target, read_only=True)
    try:
        assert book.sheetnames == ["Contracts", "Fields"]
    finally:
        book.close()
    assert _sheet_rows(target, "Contracts")[0] == CONTRACT_HEADERS
    assert _sheet_rows(target, "Fields")[0] == FIELD_HEADERS


def test_one_row_per_contract_in_list_order(
    service: ContractService, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    target = tmp_path / "rows.xlsx"
    service.export_xlsx(ALL, target)
    listed = service.list(ALL).items

    rows = _sheet_rows(target, "Contracts")[1:]

    assert len(rows) == len(listed) == len(known)
    assert [row[0] for row in rows] == list(range(1, len(listed) + 1))
    assert {str(row[PATH_COLUMN]) for row in rows} == {str(item.path) for item in known}
    for number, item in enumerate(listed, start=1):
        assert rows[number - 1][PATH_COLUMN] == str(item.path)
        assert rows[number - 1][1] == item.summary.number
        assert rows[number - 1][5] == ("; ".join(item.parties) or None)


def test_amounts_are_numbers_and_dates_are_date_cells(
    service: ContractService,
    connect: Connect,
    known: tuple[KnownContract, ...],
    tmp_path: Path,
) -> None:
    target = tmp_path / "typed.xlsx"
    service.export_xlsx(ALL, target)
    rows = _contract_rows(target)
    settled = settled_record_ids(connect)

    for item in known:
        row = rows[str(item.path)]
        if item.amount is None:
            assert row[6] is None and row[8] is None
        else:
            assert isinstance(row[6], int | float)
            assert Decimal(str(row[6])) == item.amount
            assert row[8] == ("yes" if item.record_id in settled else "no")
        if item.signing_date is not None:
            assert isinstance(row[3], datetime) and row[3].date() == item.signing_date
        if item.end_date is not None:
            assert isinstance(row[4], datetime) and row[4].date() == item.end_date


def test_copies_column_counts_the_other_files_of_the_contract(
    service: ContractService, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    target = tmp_path / "copies.xlsx"
    service.export_xlsx(ALL, target)
    rows = _contract_rows(target)
    expected = truth_copy_counts(known)

    assert len(rows) == len(known)
    for item in known:
        assert rows[str(item.path)][COPIES_COLUMN] == expected[item.record_id]
    assert any(count == 1 for count in expected.values())


def test_fields_sheet_has_every_field_with_its_typed_value(
    service: ContractService, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    target = tmp_path / "fields.xlsx"
    service.export_xlsx(ALL, target)
    numbers = {str(row[PATH_COLUMN]): row[0] for row in _sheet_rows(target, "Contracts")[1:]}
    fields = _field_rows(target)

    expected = 0
    for item in known:
        detail = service.show(item.record_id)
        assert detail is not None
        expected += len(detail.stored.record.fields)
        amount = item.value("contract_value")
        if isinstance(amount, Decimal):
            values = [
                row[3]
                for row in fields
                if row[0] == numbers[str(item.path)] and row[1] == "contract_value"
            ]
            assert len(values) == 1 and Decimal(str(values[0])) == amount
    assert len(fields) == expected


def test_text_that_starts_with_equals_stays_text(
    scratch: Connect, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    service = ContractService(scratch, index_exists=lambda: True)
    answer_field(scratch, known[0], "title", 0, state=FieldState.CORRECTED, value="=1+1 SUM")
    target = tmp_path / "formula.xlsx"

    service.export_xlsx(ALL, target)

    book = load_workbook(target)
    try:
        sheet = book["Contracts"]
        titles = [
            sheet.cell(row=row, column=TITLE_COLUMN + 1) for row in range(2, sheet.max_row + 1)
        ]
    finally:
        book.close()
    assert [cell.value for cell in titles].count("'=1+1 SUM") == 1
    assert all(cell.data_type != "f" for cell in titles)


def test_as_written_text_is_cut_to_an_excel_cell(
    scratch: Connect, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    service = ContractService(scratch, index_exists=lambda: True)
    conn = scratch()
    try:
        conn.execute(
            "UPDATE document_fields SET raw = ? WHERE record_id = ? AND name = 'title'",
            ("x" * (CELL_LIMIT + 500), known[0].record_id),
        )
        conn.commit()
    finally:
        conn.close()
    target = tmp_path / "long.xlsx"

    service.export_xlsx(ALL, target)

    written = [str(row[7]) for row in _field_rows(target) if row[1] == "title"]
    assert max(len(text) for text in written) == CELL_LIMIT


def test_existing_file_is_refused_and_unchanged(service: ContractService, tmp_path: Path) -> None:
    target = tmp_path / "kept.xlsx"
    target.write_bytes(b"not a workbook, but it is the user's file")
    before = target.read_bytes()

    with pytest.raises(TargetExistsError):
        service.export_xlsx(ALL, target)

    assert target.read_bytes() == before
    assert not (tmp_path / "kept.xlsx.tmp").exists()


def test_overwrite_replaces_the_file(service: ContractService, tmp_path: Path) -> None:
    target = tmp_path / "replaced.xlsx"
    target.write_bytes(b"old")

    written = service.export_xlsx(ALL, target, overwrite=True)

    assert written == service.list(ALL).total
    assert _sheet_rows(target, "Contracts")[0] == CONTRACT_HEADERS


def test_no_index_writes_the_headers_only(tmp_path: Path) -> None:
    def refuse() -> IndexConnection:
        raise AssertionError("no connection is opened without an index file")

    empty = ContractService(refuse, index_exists=lambda: False)
    target = tmp_path / "empty.xlsx"

    assert empty.export_xlsx(ALL, target) == 0
    assert _sheet_rows(target, "Contracts") == [CONTRACT_HEADERS]
    assert _sheet_rows(target, "Fields") == [FIELD_HEADERS]


def test_corrected_value_is_written_to_the_export(
    scratch: Connect, known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    service = ContractService(scratch, index_exists=lambda: True)
    item = next(c for c in known if c.amount is not None)
    corrected = Decimal("7654321.25")
    answer_field(scratch, item, "contract_value", 0, state=FieldState.CORRECTED, value=corrected)
    target = tmp_path / "corrected.xlsx"

    service.export_xlsx(ALL, target)

    row = _contract_rows(target)[str(item.path)]
    assert Decimal(str(row[6])) == corrected
    fields = [r for r in _field_rows(target) if r[0] == row[0] and r[1] == "contract_value"]
    assert len(fields) == 1 and Decimal(str(fields[0][3])) == corrected
    assert fields[0][4] == "corrected"
