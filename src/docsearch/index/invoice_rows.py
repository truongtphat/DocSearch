"""Row ⇄ domain mapping for the invoice tables (migration 0011, M13-T05).

Amounts are stored as decimal text (``str(Decimal)``, scale kept) and read back with
``Decimal(text)``; never float. ``*_minor`` integers are only sort and range keys:
``to_minor`` and ``from_minor`` convert between them. Tax codes are kept as written;
the ``*_tax_key`` columns hold them with the spaces removed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceFlag, InvoiceLine, RateSummary
from docsearch.index.invoice_keys import (
    from_minor,
    number_key,
    serial_key,
    strip_tax_code,
    to_minor,
)
from docsearch.index.invoice_read_rows import (
    flags_from_rows,
    invoice_from_row,
    stored_from_parts,
    sum_or_zero,
    summary_from_row,
)

__all__ = [
    "INVOICE_COLUMNS",
    "SUMMARY_COLUMNS",
    "dec_text",
    "flag_params",
    "flags_from_rows",
    "from_minor",
    "invoice_from_row",
    "invoice_params",
    "line_params",
    "number_key",
    "rate_params",
    "serial_key",
    "stored_from_parts",
    "strip_tax_code",
    "sum_or_zero",
    "summary_from_row",
    "to_minor",
]

# Columns read back for a full invoice (``get``), in the order ``invoice_from_row`` expects.
INVOICE_COLUMNS: tuple[str, ...] = (
    "id",
    "file_id",
    "form",
    "serial",
    "number",
    "issue_date",
    "signing_date",
    "currency",
    "exchange_rate",
    "seller_name",
    "seller_tax_code",
    "seller_address",
    "buyer_name",
    "buyer_tax_code",
    "buyer_address",
    "buyer_person",
    "subtotal",
    "vat_total",
    "discount_total",
    "total",
    "total_in_words",
    "tax_authority_code",
    "signature_present",
    "kind",
    "related_invoice",
    "pdf_file_id",
    "pdf_link",
)

# Columns read back for one list row, in the order ``summary_from_row`` expects.
SUMMARY_COLUMNS: str = (
    "i.id, i.file_id, i.form, i.serial, i.number, i.issue_date, i.seller_name, "
    "i.seller_tax_code, i.buyer_name, i.buyer_tax_code, i.currency, i.subtotal, i.vat_total, "
    "i.total, i.pdf_file_id"
)


def dec_text(value: Decimal | None) -> str | None:
    """Decimal as stored text, keeping the written scale."""
    return None if value is None else str(value)


def _flag_values(values: tuple[tuple[str, str], ...]) -> str:
    return json.dumps([list(pair) for pair in values], ensure_ascii=False, separators=(",", ":"))


def invoice_params(
    invoice: EInvoice, fold: Callable[[str], str], file_id: int, flag_count: int
) -> dict[str, object]:
    """Named parameters for the ``invoices`` insert."""
    return {
        "file_id": file_id,
        "form": invoice.form,
        "serial": invoice.serial,
        "number": invoice.number,
        "issue_date": invoice.issue_date.isoformat(),
        "signing_date": None if invoice.signing_date is None else invoice.signing_date.isoformat(),
        "currency": invoice.currency,
        "exchange_rate": dec_text(invoice.exchange_rate),
        "seller_name": invoice.seller.name,
        "seller_tax_code": invoice.seller.tax_code,
        "seller_tax_key": strip_tax_code(invoice.seller.tax_code),
        "seller_address": invoice.seller.address,
        "seller_key": fold(invoice.seller.name),
        "serial_key": serial_key(invoice.serial),
        "number_key": number_key(invoice.number),
        "buyer_name": invoice.buyer.name,
        "buyer_tax_code": invoice.buyer.tax_code,
        "buyer_tax_key": strip_tax_code(invoice.buyer.tax_code),
        "buyer_address": invoice.buyer.address,
        "buyer_person": invoice.buyer.buyer_name,
        "buyer_key": fold(invoice.buyer.name),
        "subtotal": dec_text(invoice.subtotal),
        "vat_total": dec_text(invoice.vat_total),
        "discount_total": dec_text(invoice.discount_total),
        "total": str(invoice.total),
        "subtotal_minor": None if invoice.subtotal is None else to_minor(invoice.subtotal),
        "vat_minor": None if invoice.vat_total is None else to_minor(invoice.vat_total),
        "total_minor": to_minor(invoice.total),
        "total_in_words": invoice.total_in_words,
        "tax_authority_code": invoice.tax_authority_code,
        "signature_present": int(invoice.signature_present),
        "kind": str(invoice.kind),
        "related_invoice": invoice.related_invoice,
        "flag_count": flag_count,
    }


def line_params(invoice_id: int, position: int, line: InvoiceLine) -> tuple[object, ...]:
    """Values for one ``invoice_lines`` insert (column order of the migration)."""
    return (
        invoice_id,
        position,
        line.number,
        line.name,
        line.unit,
        dec_text(line.quantity),
        dec_text(line.unit_price),
        dec_text(line.discount),
        dec_text(line.amount),
        line.vat_rate,
        int(line.is_discount_line),
    )


def rate_params(invoice_id: int, position: int, rate: RateSummary) -> tuple[object, ...]:
    """Values for one ``invoice_rates`` insert."""
    return (
        invoice_id,
        position,
        rate.vat_rate,
        str(rate.taxable_amount),
        dec_text(rate.vat_amount),
    )


def flag_params(invoice_id: int, position: int, flag: InvoiceFlag) -> tuple[object, ...]:
    """Values for one ``invoice_flags`` insert."""
    return (invoice_id, position, flag.code, flag.message_key, _flag_values(flag.values))
