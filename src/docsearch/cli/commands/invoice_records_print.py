"""Text and JSON of one PDF or scan invoice record: ``invoices show r12`` (M15-T14).

The record's values come from its list row, so they are the values the list shows. Its fields
print one line each with the value, the page and the state (``sure``, ``check``, ``confirmed``,
``corrected`` or ``rejected``), as ``contracts show`` does. Values read from the PDF are text from
the document, printed here on purpose. Nothing here reads the index. The JSON keys are documented
in ``docs/cli-json.md`` and tested against it.
"""

from __future__ import annotations

from typing import Any

import typer

from docsearch.cli.commands.contracts_print import NO_CELL, field_dict, field_line, print_copies
from docsearch.cli.commands.invoice_list_print import row_dict, total_text
from docsearch.domain.invoice import InvoiceFlag
from docsearch.domain.invoice_record import InvoiceRecordDetail, ref_of


def detail_dict(detail: InvoiceRecordDetail) -> dict[str, Any]:
    """The Invoice detail of one record: the row keys, every field and the copy files."""
    data = row_dict(detail.row, detail.path, detail.path)
    data["fields"] = [field_dict(field) for field in detail.stored.record.fields]
    data["copy_files"] = [str(copy.path) for copy in detail.copies]
    return data


def _flags_lines(flags: tuple[InvoiceFlag, ...]) -> list[str]:
    if not flags:
        return ["Flags: none"]
    lines = ["Flags:"]
    for flag in flags:
        values = ", ".join(f"{name} {value}" for name, value in flag.values)
        lines.append(f"  {flag.code}: {values}" if values else f"  {flag.code}")
    return lines


def print_detail_text(detail: InvoiceRecordDetail) -> None:
    """The header, the file, one line per field, the failed checks, then the copies."""
    row = detail.row
    number = NO_CELL if row.number is None else row.number
    seller = NO_CELL if row.seller_name is None else row.seller_name
    settled = "yes" if row.settled else "no"
    typer.echo(f"Invoice {ref_of(row)} ({row.source.value}): {number}")
    typer.echo(f"Seller: {seller}   Total: {total_text(row)}")
    typer.echo(f"Amounts settled: {settled}   To check: {row.check_count}")
    typer.echo(f"File: {detail.path}")
    typer.echo("Fields:")
    for field in detail.stored.record.fields:
        typer.echo(field_line(field))
    for line in _flags_lines(detail.flags):
        typer.echo(line)
    print_copies(detail.copies)
