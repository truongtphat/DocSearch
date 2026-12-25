"""Shaping of the ``get_invoices`` rows and totals (M13-T16, M15-T15).

A details row names the document (``document_type``, ``ref``, ``source``), the file that
``read_page`` can open (``document_id``, the PDF or scan, ``null`` for an XML invoice without a
PDF), the file name only and the counts. An XML row adds the form, serial, number, date, currency
and flag codes, which the e-invoice XML holds. A PDF or scan row has none of those at this level:
its values and flags are read from its text, so they appear only in ``content`` for a text client.
Parties, tax codes and amounts are document content; they are wrapped in ``content``. Amounts are
exact decimals as strings, as in the CLI.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE
from docsearch.agent_tools.record_shape import amount_text, iso_text
from docsearch.agent_tools.shaping import file_name_of
from docsearch.domain.document_fields import DocumentType
from docsearch.domain.invoice_list import InvoiceListTotals, InvoiceRow, InvoiceSource
from docsearch.domain.invoice_record import ref_of


def _file_name(row: InvoiceRow, file_paths: Mapping[int, Path]) -> str | None:
    """The name of the row's own file (the XML, PDF or scan); None when its path is unknown."""
    path = file_paths.get(row.file_id)
    return None if path is None else file_name_of(path)


def _details_common(row: InvoiceRow, file_paths: Mapping[int, Path]) -> dict[str, object]:
    return {
        "document_type": DocumentType.INVOICE.value,
        "ref": ref_of(row),
        "source": row.source.value,
        "document_id": row.pdf_file_id,
        "file_name": _file_name(row, file_paths),
        "has_pdf": row.pdf_file_id is not None,
        "to_check": row.check_count,
        "copies": row.copies,
    }


def details_row(row: InvoiceRow, file_paths: Mapping[int, Path]) -> dict[str, object]:
    """One invoice row at file-details level; the XML keys only for an XML invoice."""
    data = _details_common(row, file_paths)
    if row.source is InvoiceSource.XML:
        data.update(_identity(row))
    return data


def _identity(row: InvoiceRow) -> dict[str, object]:
    """What names the invoice, and its flags: file details for an XML invoice; document content
    for a PDF or scan, where they are read from the text."""
    return {
        "form": row.form,
        "serial": row.serial,
        "number": row.number,
        "issue_date": iso_text(row.issue_date),
        "currency": row.currency,
        "flags": list(row.flag_codes),
    }


def _content_common(row: InvoiceRow) -> dict[str, object]:
    return {
        "notice": DOCUMENT_CONTENT_NOTICE,
        "settled": row.settled,
        "seller": row.seller_name,
        "seller_tax_code": row.seller_tax_code,
        "buyer": row.buyer_name,
        "buyer_tax_code": row.buyer_tax_code,
        "subtotal": amount_text(row.subtotal),
        "vat": amount_text(row.vat_total),
        "total": amount_text(row.total),
    }


def text_row(
    row: InvoiceRow,
    file_paths: Mapping[int, Path],
    *,
    with_fields: bool = False,
    fields: Sequence[dict[str, object]] | None = None,
) -> dict[str, object]:
    """The details row plus ``content``. A PDF or scan row with ``with_fields`` also gets
    ``content.fields``: ``fields``, or None when the record is gone. An XML row never gets it.
    """
    data = details_row(row, file_paths)
    content = _content_common(row)
    if row.source is not InvoiceSource.XML:
        content.update(_identity(row))
        if with_fields:
            content["fields"] = None if fields is None else list(fields)
    data["content"] = content
    return data


def totals_list(lines: Sequence[InvoiceListTotals]) -> list[dict[str, object]]:
    """The totals per currency as strings: count, subtotal, VAT and total, and what is left out."""
    return [
        {
            "currency": line.currency,
            "count": line.count,
            "subtotal": f"{line.subtotal:f}",
            "vat": f"{line.vat_total:f}",
            "total": f"{line.total:f}",
            "to_check": line.to_check,
            "copies": line.copies,
        }
        for line in lines
    ]
