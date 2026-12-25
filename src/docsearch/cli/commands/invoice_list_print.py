"""Text and JSON of ``invoices list`` over both sources (M13-T09, M15-T14).

Each row is an XML invoice (ref ``12``) or a PDF or scan record (ref ``r12``). An amount that is
not settled is shown with `` ?`` after it, and one line under the table says what the mark means.
Totals lines name the amounts left out of the sums (to check, copies, no currency) only when there
are some. Amounts are strings in JSON. Nothing here reads the index: the command passes the
service results in. The JSON keys are documented in ``docs/cli-json.md`` and tested against it.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import typer

from docsearch.cli.commands.invoices_print import amount_text
from docsearch.cli.output import INVOICES_SCHEMA_VERSION, print_table
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceListTotals,
    InvoiceListTotalsReport,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.domain.invoice_record import ref_of
from docsearch.text.amounts import format_amount

LIST_HEADERS: tuple[str, ...] = (
    "ID",
    "Source",
    "Date",
    "Form/Serial/Number",
    "Seller",
    "Total",
    "Cur",
    "Flags",
)
NO_CELL = "-"
NO_FLAGS = "-"
UNSETTLED_MARK = " ?"
UNSETTLED_LINE = "? = not settled yet: the amount is left out of the totals until it is checked."


def _or_dash(text: str | None) -> str:
    return NO_CELL if text is None else text


def _iso(day: date | None) -> str | None:
    """The ISO text of a date; None stays None."""
    return None if day is None else day.isoformat()


def total_text(row: InvoiceRow) -> str:
    """The total of a row as text: the currency format, `` ?`` when not settled; ``-`` if none."""
    if row.total is None:
        return NO_CELL
    text = f"{row.total:f}" if row.currency is None else format_amount(row.total, row.currency)
    return text if row.settled else text + UNSETTLED_MARK


def _form_cell(row: InvoiceRow) -> str:
    return "/".join(_or_dash(part) for part in (row.form, row.serial, row.number))


def _list_cells(row: InvoiceRow) -> list[object]:
    return [
        ref_of(row),
        row.source.value,
        _or_dash(_iso(row.issue_date)),
        _form_cell(row),
        _or_dash(row.seller_name),
        total_text(row),
        _or_dash(row.currency),
        ", ".join(row.flag_codes) or NO_FLAGS,
    ]


def totals_line(line: InvoiceListTotals) -> str:
    """One line per currency: count, subtotal, VAT and total; the amounts left out when any."""
    cur = line.currency
    parts = [
        f"{cur}: count {line.count}",
        f"subtotal {format_amount(line.subtotal, cur)}",
        f"VAT {format_amount(line.vat_total, cur)}",
        f"total {format_amount(line.total, cur)}",
    ]
    if line.to_check:
        parts.append(f"{line.to_check} to check (not added)")
    if line.copies:
        parts.append(f"{_noun(line.copies, 'copy', 'copies')} (counted once)")
    return " \u00b7 ".join(parts)


def _noun(count: int, one: str, many: str) -> str:
    """The count and the noun in its singular or plural form: "1 copy", "2 copies"."""
    return f"{count} {one if count == 1 else many}"


def _holds_unsettled(page: InvoiceListPage) -> bool:
    return any(row.total is not None and not row.settled for row in page.items)


def _without_currency_line(count: int) -> str:
    return f"{_noun(count, 'amount', 'amounts')} without a currency (not added)"


def print_list_text(page: InvoiceListPage, report: InvoiceListTotalsReport) -> None:
    """The table of one page, the marks explained when used, the range and the totals."""
    if page.total == 0:
        typer.echo("No invoices match the filters.")
        return
    if not page.items:
        typer.echo(f"No invoices on this page; {page.total} match.")
    else:
        print_table(LIST_HEADERS, [_list_cells(row) for row in page.items])
        if _holds_unsettled(page):
            typer.echo(UNSETTLED_LINE)
        first, last = page.offset + 1, page.offset + len(page.items)
        typer.echo(f"Showing {first}\u2013{last} of {page.total} invoices.")
    for line in report.lines:
        typer.echo(totals_line(line))
    if report.without_currency:
        typer.echo(_without_currency_line(report.without_currency))


def query_dict(query: InvoiceListQuery, sort_name: str) -> dict[str, Any]:
    """The filters of a list as JSON: dates as ``YYYY-MM-DD``, amounts as strings."""
    base = query.base
    return {
        "seller": base.seller,
        "buyer": base.buyer,
        "tax_code": base.tax_code,
        "total_min": amount_text(base.total_min),
        "total_max": amount_text(base.total_max),
        "period": None if base.period is None else base.period.value,
        "date_from": _iso(base.date_from),
        "date_to": _iso(base.date_to),
        "flagged_only": base.flagged_only,
        "currency": base.currency,
        "sort": sort_name,
        "limit": base.limit,
        "offset": base.offset,
        "sources": [item.value for item in InvoiceSource if item in query.sources],
        "needs_checking": query.needs_checking,
    }


def _optional_path(path: Path | None) -> str | None:
    return None if path is None else str(path)


def row_dict(row: InvoiceRow, file: Path | None, pdf: Path | None) -> dict[str, Any]:
    """The Invoice row of one listed invoice or record: the keys of a list entry.

    ``file`` is the XML file of an XML invoice, or the PDF or scan of a record; ``pdf`` is the
    linked PDF of an XML invoice, or the same file as ``file`` for a record.
    """
    return {
        "id": row.id,
        "ref": ref_of(row),
        "source": row.source.value,
        "settled": row.settled,
        "to_check": row.check_count,
        "copies": row.copies,
        "file": _optional_path(file),
        "form": row.form,
        "serial": row.serial,
        "number": row.number,
        "issue_date": _iso(row.issue_date),
        "seller": row.seller_name,
        "seller_tax_code": row.seller_tax_code,
        "buyer": row.buyer_name,
        "buyer_tax_code": row.buyer_tax_code,
        "currency": row.currency,
        "subtotal": amount_text(row.subtotal),
        "vat": amount_text(row.vat_total),
        "total": amount_text(row.total),
        "flags": list(row.flag_codes),
        "pdf": _optional_path(pdf),
    }


def page_rows(page: InvoiceListPage) -> list[dict[str, Any]]:
    """The Invoice rows of one page; the paths come with the page, so no row reads the index."""
    rows: list[dict[str, Any]] = []
    for row in page.items:
        pdf_id = row.pdf_file_id
        pdf = None if pdf_id is None else page.file_paths.get(pdf_id)
        rows.append(row_dict(row, page.file_paths.get(row.file_id), pdf))
    return rows


def totals_dict(line: InvoiceListTotals) -> dict[str, Any]:
    """The Invoice totals of one currency."""
    return {
        "currency": line.currency,
        "count": line.count,
        "subtotal": f"{line.subtotal:f}",
        "vat": f"{line.vat_total:f}",
        "total": f"{line.total:f}",
        "to_check": line.to_check,
        "copies": line.copies,
    }


def list_dict(
    query: InvoiceListQuery,
    sort_name: str,
    page: InvoiceListPage,
    report: InvoiceListTotalsReport,
) -> dict[str, Any]:
    """The whole JSON of ``invoices list``."""
    return {
        "schema_version": INVOICES_SCHEMA_VERSION,
        "query": query_dict(query, sort_name),
        "total": page.total,
        "offset": page.offset,
        "invoices": page_rows(page),
        "totals": [totals_dict(line) for line in report.lines],
        "without_currency": report.without_currency,
    }
