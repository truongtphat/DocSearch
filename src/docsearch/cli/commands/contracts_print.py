"""Text and JSON shapes of the ``contracts`` commands (M15-T09).

Amounts are strings in JSON (exact decimals; a JSON number would lose cents in many tools) and
dates are ``YYYY-MM-DD``. Text uses the Vietnamese separators through ``format_amount``. A value
that is not settled yet is shown with `` ?`` after it, and one line under the table says what the
mark means. Contract values, parties and ``as_written`` are text from the documents, printed here
on purpose. Nothing here reads the index; the commands pass the service results in. The JSON keys
are documented in ``docs/cli-json.md`` and tested against it.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import typer

from docsearch.cli.commands.invoices_print import amount_text
from docsearch.cli.output import JSON_SCHEMA_VERSION, print_table
from docsearch.domain.contract_query import (
    ContractCopy,
    ContractDetail,
    ContractPage,
    ContractQuery,
    ContractRow,
)
from docsearch.domain.document_fields import DocumentField, FieldState, FieldValue
from docsearch.domain.document_lists import DocumentSummary, DocumentTotals
from docsearch.text.amounts import format_amount

LIST_HEADERS: tuple[str, ...] = (
    "ID",
    "Signed",
    "Number",
    "Parties",
    "Value",
    "Cur",
    "Ends",
    "To check",
    "Copies",
)
NO_CELL = "-"
UNSETTLED_MARK = " ?"
UNSETTLED_LINE = "? = not settled yet: the value is left out of the totals until it is checked."
COPIES_LINE = "Copies of the same contract count once in the totals."


def _iso(day: date | None) -> str | None:
    return None if day is None else day.isoformat()


def _or_dash(text: str | None) -> str:
    return NO_CELL if text is None else text


def value_text(value: FieldValue | None) -> str | None:
    """A field value as text: ISO for a date, exact decimal for an amount, the text as is."""
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return amount_text(value)
    return value


def _value_cell(item: DocumentSummary) -> str:
    if item.value is None:
        return NO_CELL
    text = f"{item.value:f}" if item.currency is None else format_amount(item.value, item.currency)
    return text if item.value_settled else text + UNSETTLED_MARK


def _list_cells(row: ContractRow) -> list[object]:
    item = row.summary
    return [
        item.id,
        _or_dash(_iso(item.main_date)),
        _or_dash(item.number),
        _or_dash("; ".join(row.parties) or None),
        _value_cell(item),
        _or_dash(item.currency),
        _or_dash(_iso(item.end_date)),
        item.check_count,
        _or_dash(str(item.copies) if item.copies else None),
    ]


def totals_line(totals: DocumentTotals) -> str:
    """One line per currency: contracts, the settled total and the values to check."""
    word = "contract" if totals.count == 1 else "contracts"
    return (
        f"{totals.currency}: {totals.count} {word}"
        f" \u00b7 total {format_amount(totals.total, totals.currency)}"
        f" \u00b7 {totals.to_check} to check"
    )


def _has_unsettled(page: ContractPage) -> bool:
    return any(
        row.summary.value is not None and not row.summary.value_settled for row in page.items
    )


def _holds_copies(page: ContractPage, totals: tuple[DocumentTotals, ...]) -> bool:
    """True when a row of the page or the totals has a copy of its contract."""
    return any(row.summary.copies for row in page.items) or any(line.copies for line in totals)


def print_list_text(page: ContractPage, totals: tuple[DocumentTotals, ...]) -> None:
    """The table of one page, the marks explained when used, the range and the totals."""
    if page.total == 0:
        typer.echo("No contracts match the filters.")
        return
    if not page.items:
        typer.echo(f"No contracts on this page; {page.total} match.")
    else:
        print_table(LIST_HEADERS, [_list_cells(row) for row in page.items])
        if _has_unsettled(page):
            typer.echo(UNSETTLED_LINE)
        first, last = page.offset + 1, page.offset + len(page.items)
        typer.echo(f"Showing {first}\u2013{last} of {page.total} contracts.")
    for line in totals:
        typer.echo(totals_line(line))
    if _holds_copies(page, totals):
        typer.echo(COPIES_LINE)


def query_dict(query: ContractQuery, sort_name: str) -> dict[str, Any]:
    """The filters of a list as JSON: dates as ``YYYY-MM-DD``, amounts as strings."""
    return {
        "party": query.party,
        "tax_code": query.tax_code,
        "value_min": amount_text(query.value_min),
        "value_max": amount_text(query.value_max),
        "date_from": _iso(query.date_from),
        "date_to": _iso(query.date_to),
        "ends_from": _iso(query.end_from),
        "ends_to": _iso(query.end_to),
        "currency": query.currency,
        "needs_checking": query.needs_checking,
        "sort": sort_name,
        "limit": query.limit,
        "offset": query.offset,
    }


def contract_row(row: ContractRow) -> dict[str, Any]:
    """The Contract row of one contract: the keys of a list entry."""
    item = row.summary
    return {
        "id": item.id,
        "file": str(row.path),
        "number": item.number,
        "title": item.title,
        "signing_date": _iso(item.main_date),
        "end_date": _iso(item.end_date),
        "parties": list(row.parties),
        "value": amount_text(item.value),
        "currency": item.currency,
        "value_settled": item.value_settled,
        "to_check": item.check_count,
        "appendix_of": row.appendix_of,
        "copies": item.copies,
    }


def totals_dict(totals: DocumentTotals) -> dict[str, Any]:
    """The Contract totals of one currency."""
    return {
        "currency": totals.currency,
        "count": totals.count,
        "total": f"{totals.total:f}",
        "to_check": totals.to_check,
    }


def list_dict(
    query: ContractQuery,
    sort_name: str,
    page: ContractPage,
    totals: tuple[DocumentTotals, ...],
) -> dict[str, Any]:
    """The whole JSON of ``contracts list``."""
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "query": query_dict(query, sort_name),
        "total": page.total,
        "offset": page.offset,
        "contracts": [contract_row(row) for row in page.items],
        "totals": [totals_dict(line) for line in totals],
    }


def field_dict(field: DocumentField) -> dict[str, Any]:
    """The Contract field of one read field, with the state of its answer."""
    read = field.read
    return {
        "name": read.name,
        "index": read.index,
        "value": value_text(field.effective),
        "read_value": value_text(read.value),
        "as_written": read.raw,
        "page": read.page,
        "level": read.level.value,
        "state": field.state.value,
    }


def detail_dict(detail: ContractDetail) -> dict[str, Any]:
    """The Contract detail: the row keys, the source of the text and every field."""
    record = detail.stored.record
    data = contract_row(detail.row)
    data["source"] = record.source.value
    data["copy_files"] = [str(copy.path) for copy in detail.copies]
    data["fields"] = [field_dict(field) for field in record.fields]
    return data


def _state_word(field: DocumentField) -> str:
    if field.state is FieldState.READ:
        return field.read.level.value
    return field.state.value


def field_line(field: DocumentField) -> str:
    """One field as a line: its label, value, page and state (shared with invoice records)."""
    read = field.read
    label = read.name if read.index == 0 else f"{read.name} {read.index + 1}"
    value = _or_dash(value_text(field.effective))
    return f"  {label}: {value}   page {read.page}   {_state_word(field)}"


def print_copies(copies: tuple[ContractCopy, ...]) -> None:
    """``Copies:`` with one path per line, or ``Copies: -`` when the contract has none."""
    if not copies:
        typer.echo(f"Copies: {NO_CELL}")
        return
    typer.echo("Copies:")
    for copy in copies:
        typer.echo(f"  {copy.path}")


def print_detail_text(detail: ContractDetail) -> None:
    """The number, the title, the file, the copies, then one line per field with its page."""
    item = detail.row.summary
    typer.echo(f"Contract {item.id}")
    typer.echo(f"Number: {_or_dash(item.number)}")
    typer.echo(f"Title: {_or_dash(item.title)}")
    typer.echo(f"File: {detail.path}")
    print_copies(detail.copies)
    typer.echo("Fields:")
    for field in detail.stored.record.fields:
        typer.echo(field_line(field))


def print_export_text(count: int, target: Path) -> None:
    """One line: how many contracts were written and where."""
    typer.echo(f"Exported {count} contracts to {target}")
