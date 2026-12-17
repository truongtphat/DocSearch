"""Shaping of the ``get_invoices`` results (M13-T16).

A details row has the invoice id, the XML file name (never its path), the form, serial, number,
issue date, currency, flag codes and whether a PDF is linked. Parties, tax codes, amounts and
totals are document content: they are added only for a text client, inside a ``content`` object
that carries the document-content notice. Amounts are exact decimals as strings, as in the CLI.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE
from docsearch.agent_tools.shaping import file_name_of
from docsearch.domain.invoice import CurrencyTotals
from docsearch.domain.invoice_query import InvoiceDetail


def amount_text(value: Decimal | None) -> str | None:
    """The exact decimal as plain text (never an exponent); None stays None."""
    return None if value is None else f"{value:f}"


def details_row(detail: InvoiceDetail) -> dict[str, object]:
    """One invoice without any party, tax code, amount or line."""
    stored = detail.stored
    inv = stored.invoice
    return {
        "document_id": stored.id,
        "file_name": file_name_of(detail.xml_path),
        "form": inv.form,
        "serial": inv.serial,
        "number": inv.number,
        "issue_date": inv.issue_date.isoformat(),
        "currency": inv.currency,
        "flags": [flag.code for flag in stored.flags],
        "has_pdf": stored.pdf_file_id is not None,
    }


def text_row(detail: InvoiceDetail) -> dict[str, object]:
    """The details row plus the parties and amounts, wrapped as document content."""
    inv = detail.stored.invoice
    row = details_row(detail)
    row["content"] = {
        "notice": DOCUMENT_CONTENT_NOTICE,
        "seller": inv.seller.name,
        "seller_tax_code": inv.seller.tax_code,
        "buyer": inv.buyer.name,
        "buyer_tax_code": inv.buyer.tax_code,
        "subtotal": amount_text(inv.subtotal),
        "vat": amount_text(inv.vat_total),
        "total": f"{inv.total:f}",
    }
    return row


def totals_list(totals: Sequence[CurrencyTotals]) -> list[dict[str, object]]:
    """The totals per currency as strings: count, subtotal, VAT and total."""
    return [
        {
            "currency": line.currency,
            "count": line.count,
            "subtotal": f"{line.subtotal:f}",
            "vat": f"{line.vat_total:f}",
            "total": f"{line.total:f}",
        }
        for line in totals
    ]
