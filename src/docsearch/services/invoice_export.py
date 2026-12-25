"""Excel export of the invoice list (M13-T08, M15-T14): Invoices, Lines, Flags and Fields sheets.

The headers are in English on purpose (see ``invoice_sheet_layout``). Numbers are written as
numbers (amounts stay exact ``Decimal`` values until the cell), dates as date cells, and every
other text through ``cell_text``, so a value that starts with ``=`` cannot become a formula. The
rows are streamed: rows come ``EXPORT_PAGE`` at a time from the list, and each one is read in full
(an XML invoice with its lines, a PDF or scan record with its fields). The sheet Invoices has one
row per listed row; its last five columns say the source, whether the amounts are settled, how
many fields still need checking, how many copies the row has and the path of its own file. A PDF
or scan row leaves the PDF and XML file columns empty. The Fields sheet is made at the
first record row, so an export without a PDF or scan keeps three sheets. The workbook adds no sum
of its own. The temporary-file save is shared with the search export (``write_workbook``).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from openpyxl import Workbook

from docsearch.domain.invoice import InvoiceFlag, InvoiceLine
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import InvoiceRecordDetail
from docsearch.services.export import cell_text, write_workbook
from docsearch.services.invoice_sheet_layout import (
    FIELD_HEADERS,
    FIELD_SHEET,
    FIELD_WIDTHS,
    FLAG_HEADERS,
    FLAG_SHEET,
    FLAG_WIDTHS,
    INVOICE_HEADERS,
    INVOICE_SHEET,
    INVOICE_WIDTHS,
    LINE_HEADERS,
    LINE_SHEET,
    LINE_WIDTHS,
)
from docsearch.services.sheet_rows import SheetRows, add_sheet, field_cells, stream_pages
from docsearch.services.sheet_rows import text_cell as _text

EXPORT_PAGE = 500

__all__ = [
    "FIELD_HEADERS",
    "FLAG_HEADERS",
    "INVOICE_HEADERS",
    "LINE_HEADERS",
    "InvoiceExportSource",
    "write_invoice_workbook",
]


class InvoiceExportSource(Protocol):
    """The part of ``InvoiceListService`` the export uses."""

    def list(self, query: InvoiceListQuery) -> InvoiceListPage:
        """One page of rows for ``query``."""
        ...

    def show_xml(self, invoice_id: int) -> InvoiceDetail | None:
        """One XML invoice in full, or None when it does not exist."""
        ...

    def show_record(self, record_id: int) -> InvoiceRecordDetail | None:
        """One PDF or scan record in full, or None when it does not exist."""
        ...


class _LazySheet:
    """A worksheet made at its first row, so an export with no PDF or scan keeps three sheets."""

    def __init__(self, make: Callable[[], SheetRows]) -> None:
        self._make = make
        self._sheet: SheetRows | None = None

    def append(self, row: Iterable[object]) -> None:
        """Add one row, making the sheet first when needed."""
        if self._sheet is None:
            self._sheet = self._make()
        self._sheet.append(row)


@dataclass(frozen=True, slots=True)
class _Sheets:
    """The worksheets of the export."""

    invoices: SheetRows
    lines: SheetRows
    flags: SheetRows
    fields: SheetRows | _LazySheet


def write_invoice_workbook(
    source: InvoiceExportSource, query: InvoiceListQuery, target: Path, *, overwrite: bool
) -> int:
    """Write the rows of ``query`` to ``target``; returns the rows written.

    With no matching row (or no index) the three sheets are written with their headers only and
    the result is 0.
    """
    return write_workbook(
        target, overwrite=overwrite, fill=lambda workbook: _fill(workbook, source, query)
    )


def _fill(workbook: Workbook, source: InvoiceExportSource, query: InvoiceListQuery) -> int:
    sheets = _Sheets(
        invoices=add_sheet(workbook, INVOICE_SHEET, INVOICE_HEADERS, INVOICE_WIDTHS),
        lines=add_sheet(workbook, LINE_SHEET, LINE_HEADERS, LINE_WIDTHS),
        flags=add_sheet(workbook, FLAG_SHEET, FLAG_HEADERS, FLAG_WIDTHS),
        fields=_LazySheet(lambda: add_sheet(workbook, FIELD_SHEET, FIELD_HEADERS, FIELD_WIDTHS)),
    )
    count = 0
    for row in _iter_rows(source, query):
        count += _write_one(count + 1, row, source, sheets)
    return count


def _write_one(number: int, row: InvoiceRow, source: InvoiceExportSource, sheets: _Sheets) -> int:
    """Write one listed row in full; 0 when it vanished since the list, else 1."""
    if row.source is InvoiceSource.XML:
        detail = source.show_xml(row.id)
        if detail is None:
            return 0
        _write_xml(number, row, detail, sheets)
        return 1
    record = source.show_record(row.id)
    if record is None:
        return 0
    _write_record(number, record, sheets)
    return 1


def _write_xml(number: int, row: InvoiceRow, detail: InvoiceDetail, sheets: _Sheets) -> None:
    sheets.invoices.append(_invoice_row(number, detail) + _tail(row, detail.xml_path))
    for line in detail.stored.invoice.lines:
        sheets.lines.append(_line_row(number, line))
    for flag in detail.stored.flags:
        sheets.flags.append(_flag_row(number, flag))


def _write_record(number: int, record: InvoiceRecordDetail, sheets: _Sheets) -> None:
    sheets.invoices.append(_record_row(number, record) + _tail(record.row, record.path))
    for flag in record.flags:
        sheets.flags.append(_flag_row(number, flag))
    for field in record.stored.record.fields:
        sheets.fields.append(field_cells(number, field))


def _iter_rows(source: InvoiceExportSource, query: InvoiceListQuery) -> Iterator[InvoiceRow]:
    """Every row of ``query`` in list order, ``EXPORT_PAGE`` rows per page."""
    return stream_pages(lambda offset: _page_of(source, query, offset))


def _page_of(
    source: InvoiceExportSource, query: InvoiceListQuery, offset: int
) -> tuple[tuple[InvoiceRow, ...], int]:
    base = replace(query.base, limit=EXPORT_PAGE, offset=offset)
    page = source.list(replace(query, base=base))
    return page.items, page.total


def _tail(row: InvoiceRow, own_file: Path) -> tuple[object, ...]:
    """The last cells of an Invoices row: source, settled, to check, copies, the row's own file."""
    return (
        row.source.value,
        "yes" if row.settled else "no",
        row.check_count,
        row.copies,
        _text(str(own_file)),
    )


def _invoice_row(number: int, detail: InvoiceDetail) -> tuple[object, ...]:
    stored = detail.stored
    invoice = stored.invoice
    return (
        number,
        _text(invoice.form),
        _text(invoice.serial),
        _text(invoice.number),
        invoice.issue_date,
        _text(invoice.seller.name),
        _text(invoice.seller.tax_code),
        _text(invoice.buyer.name),
        _text(invoice.buyer.tax_code),
        _text(invoice.currency),
        invoice.exchange_rate,
        invoice.subtotal,
        invoice.vat_total,
        invoice.discount_total,
        invoice.total,
        _text(", ".join(flag.code for flag in stored.flags) or None),
        _text(stored.pdf_link),
        _text(str(detail.xml_path)),
    )


def _record_row(number: int, record: InvoiceRecordDetail) -> tuple[object, ...]:
    """An Invoices row of a PDF or scan: its values as listed; its file is in the File column."""
    row = record.row
    return (
        number,
        _text(row.form),
        _text(row.serial),
        _text(row.number),
        row.issue_date,
        _text(row.seller_name),
        _text(row.seller_tax_code),
        _text(row.buyer_name),
        _text(row.buyer_tax_code),
        _text(row.currency),
        None,
        row.subtotal,
        row.vat_total,
        None,
        row.total,
        _text(", ".join(flag.code for flag in record.flags) or None),
        None,
        None,
    )


def _line_row(invoice_number: int, line: InvoiceLine) -> tuple[object, ...]:
    return (
        invoice_number,
        line.number,
        _text(line.name),
        _text(line.unit),
        line.quantity,
        line.unit_price,
        line.discount,
        line.amount,
        _text(line.vat_rate),
        "yes" if line.is_discount_line else None,
    )


def _flag_row(invoice_number: int, flag: InvoiceFlag) -> tuple[object, ...]:
    details = "; ".join(f"{name}={value}" for name, value in flag.values)
    return (invoice_number, cell_text(flag.code), _text(details or None))
