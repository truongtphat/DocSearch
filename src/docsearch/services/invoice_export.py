"""Excel export of the invoice list (M13-T08): the Invoices, Lines and Flags sheets.

The headers are in English on purpose: this is a data file for spreadsheets, not part of the
user interface, so it is not translated. Numbers are written as numbers (amounts stay exact
``Decimal`` values until the cell), dates as date cells, and every other text through
``cell_text``, so a value that starts with ``=`` cannot become a formula. The rows are
streamed: invoices come ``EXPORT_PAGE`` at a time from ``list``, and each one is read in full
with ``show``. The temporary-file save is shared with the search export (``write_workbook``).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from openpyxl import Workbook

from docsearch.domain.invoice import InvoiceFlag, InvoiceLine, InvoiceSummary
from docsearch.domain.invoice_query import InvoiceDetail, InvoicePage, InvoiceQuery
from docsearch.services.export import cell_text, write_workbook
from docsearch.services.sheet_rows import add_sheet, stream_pages
from docsearch.services.sheet_rows import text_cell as _text

EXPORT_PAGE = 500
INVOICE_SHEET = "Invoices"
LINE_SHEET = "Lines"
FLAG_SHEET = "Flags"
INVOICE_HEADERS: tuple[str, ...] = (
    "No.",
    "Form",
    "Serial",
    "Number",
    "Issue date",
    "Seller",
    "Seller tax code",
    "Buyer",
    "Buyer tax code",
    "Currency",
    "Exchange rate",
    "Subtotal",
    "VAT",
    "Discount",
    "Total",
    "Flags",
    "PDF",
    "XML file",
)
INVOICE_WIDTHS: tuple[int, ...] = (
    8,
    8,
    12,
    12,
    14,
    40,
    16,
    40,
    16,
    10,
    14,
    16,
    14,
    14,
    16,
    30,
    10,
    70,
)
LINE_HEADERS: tuple[str, ...] = (
    "Invoice No.",
    "Line",
    "Item",
    "Unit",
    "Quantity",
    "Unit price",
    "Discount",
    "Amount",
    "VAT rate",
    "Discount line",
)
LINE_WIDTHS: tuple[int, ...] = (12, 8, 40, 10, 12, 14, 14, 16, 10, 14)
FLAG_HEADERS: tuple[str, ...] = ("Invoice No.", "Check", "Details")
FLAG_WIDTHS: tuple[int, ...] = (12, 24, 80)


class InvoiceSource(Protocol):
    """The part of ``InvoiceService`` the export uses."""

    def list(self, query: InvoiceQuery) -> InvoicePage:
        """One page of invoices for ``query``."""
        ...

    def show(self, invoice_id: int) -> InvoiceDetail | None:
        """One invoice in full, or None when it does not exist."""
        ...


def write_invoice_workbook(
    source: InvoiceSource, query: InvoiceQuery, target: Path, *, overwrite: bool
) -> int:
    """Write the invoices of ``query`` to ``target``; returns the invoices written.

    With no matching invoice (or no index) the three sheets are written with their headers
    only and the result is 0.
    """
    return write_workbook(
        target, overwrite=overwrite, fill=lambda workbook: _fill(workbook, source, query)
    )


def _fill(workbook: Workbook, source: InvoiceSource, query: InvoiceQuery) -> int:
    invoices = add_sheet(workbook, INVOICE_SHEET, INVOICE_HEADERS, INVOICE_WIDTHS)
    lines = add_sheet(workbook, LINE_SHEET, LINE_HEADERS, LINE_WIDTHS)
    flags = add_sheet(workbook, FLAG_SHEET, FLAG_HEADERS, FLAG_WIDTHS)
    count = 0
    for detail in _iter_details(source, query):
        count += 1
        invoices.append(_invoice_row(count, detail))
        for line in detail.stored.invoice.lines:
            lines.append(_line_row(count, line))
        for flag in detail.stored.flags:
            flags.append(_flag_row(count, flag))
    return count


def _iter_details(source: InvoiceSource, query: InvoiceQuery) -> Iterator[InvoiceDetail]:
    """Every invoice of ``query`` in list order, read in full, ``EXPORT_PAGE`` rows per page."""
    for item in stream_pages(lambda offset: _page_of(source, query, offset)):
        detail = source.show(item.id)
        if detail is not None:
            yield detail


def _page_of(
    source: InvoiceSource, query: InvoiceQuery, offset: int
) -> tuple[tuple[InvoiceSummary, ...], int]:
    page = source.list(replace(query, limit=EXPORT_PAGE, offset=offset))
    return page.items, page.total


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
