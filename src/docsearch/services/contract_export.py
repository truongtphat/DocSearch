"""Excel export of the contract list (M15-T09): the Contracts and Fields sheets.

The headers are in English on purpose: this is a data file for spreadsheets. Amounts are written
as numbers and dates as date cells; every other text goes through ``cell_text``, so a value that
starts with ``=`` cannot become a formula. A field's "As written" text is cut to the length an
Excel cell holds. The rows are streamed: contracts come ``EXPORT_PAGE`` at a time from ``list``,
and each one is read in full with ``show``. The temporary-file save is shared with the search
export (``write_workbook``).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from openpyxl import Workbook

from docsearch.domain.contract_query import ContractDetail, ContractPage, ContractQuery, ContractRow
from docsearch.domain.document_fields import DocumentField, FieldValue
from docsearch.services.export import cell_text, write_workbook
from docsearch.services.sheet_rows import add_sheet, stream_pages, text_cell

EXPORT_PAGE = 500
CELL_LIMIT = 32767
CONTRACT_SHEET = "Contracts"
FIELD_SHEET = "Fields"
CONTRACT_HEADERS: tuple[str, ...] = (
    "No.",
    "Number",
    "Title",
    "Signing date",
    "End date",
    "Parties",
    "Value",
    "Currency",
    "Value settled",
    "To check",
    "Copies",
    "Appendix of",
    "File",
)
CONTRACT_WIDTHS: tuple[int, ...] = (8, 20, 50, 14, 14, 60, 18, 10, 14, 10, 10, 24, 70)
FIELD_HEADERS: tuple[str, ...] = (
    "Contract No.",
    "Field",
    "Index",
    "Value",
    "State",
    "Level",
    "Page",
    "As written",
)
FIELD_WIDTHS: tuple[int, ...] = (12, 24, 8, 40, 12, 10, 8, 80)


class ContractSource(Protocol):
    """The part of ``ContractService`` the export uses."""

    def list(self, query: ContractQuery) -> ContractPage:
        """One page of contracts for ``query``."""
        ...

    def show(self, record_id: int) -> ContractDetail | None:
        """One contract in full, or None when it does not exist."""
        ...


def write_contract_workbook(
    source: ContractSource, query: ContractQuery, target: Path, *, overwrite: bool
) -> int:
    """Write the contracts of ``query`` to ``target``; returns the contracts written.

    With no matching contract (or no index) both sheets are written with their headers only.
    """
    return write_workbook(
        target, overwrite=overwrite, fill=lambda workbook: _fill(workbook, source, query)
    )


def _fill(workbook: Workbook, source: ContractSource, query: ContractQuery) -> int:
    contracts = add_sheet(workbook, CONTRACT_SHEET, CONTRACT_HEADERS, CONTRACT_WIDTHS)
    fields = add_sheet(workbook, FIELD_SHEET, FIELD_HEADERS, FIELD_WIDTHS)
    count = 0
    for detail in _iter_details(source, query):
        count += 1
        contracts.append(_contract_cells(count, detail.row))
        for field in detail.stored.record.fields:
            fields.append(_field_cells(count, field))
    return count


def _page_of(
    source: ContractSource, query: ContractQuery, offset: int
) -> tuple[tuple[ContractRow, ...], int]:
    page = source.list(replace(query, limit=EXPORT_PAGE, offset=offset))
    return page.items, page.total


def _iter_details(source: ContractSource, query: ContractQuery) -> Iterator[ContractDetail]:
    """Every contract of ``query`` in list order, read in full; one left out if it vanished."""
    for item in stream_pages(lambda offset: _page_of(source, query, offset)):
        detail = source.show(item.summary.id)
        if detail is not None:
            yield detail


def _settled_text(value: Decimal | None, settled: bool) -> str | None:
    if value is None:
        return None
    return "yes" if settled else "no"


def _contract_cells(number: int, row: ContractRow) -> tuple[object, ...]:
    item = row.summary
    return (
        number,
        text_cell(item.number),
        text_cell(item.title),
        item.main_date,
        item.end_date,
        text_cell("; ".join(row.parties) or None),
        item.value,
        text_cell(item.currency),
        _settled_text(item.value, item.value_settled),
        item.check_count,
        item.copies,
        text_cell(row.appendix_of),
        text_cell(str(row.path)),
    )


def _typed(value: FieldValue | None) -> object:
    """A date or number stays typed; text goes through ``cell_text``; a rejected value is empty."""
    if isinstance(value, str):
        return cell_text(value)
    return value


def _field_cells(number: int, field: DocumentField) -> tuple[object, ...]:
    read = field.read
    return (
        number,
        cell_text(read.name),
        read.index,
        _typed(field.effective),
        field.state.value,
        read.level.value,
        read.page,
        cell_text(read.raw)[:CELL_LIMIT],
    )
