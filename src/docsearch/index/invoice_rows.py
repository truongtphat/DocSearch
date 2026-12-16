"""Row ⇄ domain mapping for the invoice tables (migration 0011, M13-T05).

Amounts are stored as decimal text (``str(Decimal)``, scale kept) and read back with
``Decimal(text)``; never float. ``*_minor`` integers are only sort and range keys:
``to_minor`` and ``from_minor`` convert between them. Tax codes are kept as written;
the ``*_tax_key`` columns hold them with the spaces removed.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from docsearch.domain.invoice import (
    EInvoice,
    InvoiceFlag,
    InvoiceKind,
    InvoiceLine,
    InvoiceSummary,
    Party,
    RateSummary,
    StoredInvoice,
)

_MINOR_SCALE = 2
_ZERO = Decimal(0)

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


def to_minor(amount: Decimal) -> int:
    """Integer minor units (amount x 100, rounded half up). A sort and range key only."""
    if not amount.is_finite():
        raise ValueError("amount must be a finite number")
    return int(amount.scaleb(_MINOR_SCALE).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def from_minor(minor: int) -> Decimal:
    """Inverse of :func:`to_minor`, with two decimal places."""
    return Decimal(minor).scaleb(-_MINOR_SCALE)


def dec_text(value: Decimal | None) -> str | None:
    """Decimal as stored text, keeping the written scale."""
    return None if value is None else str(value)


def strip_tax_code(code: str | None) -> str | None:
    """The search key of a tax code: all whitespace removed; a blank or missing code is None."""
    if code is None:
        return None
    compact = "".join(code.split())
    return compact or None


def _text(value: object) -> str:
    return str(value)


def _opt_text(value: object) -> str | None:
    return None if value is None else str(value)


def _opt_dec(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _opt_date(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))


def _flag_values(values: tuple[tuple[str, str], ...]) -> str:
    return json.dumps([list(pair) for pair in values], ensure_ascii=False, separators=(",", ":"))


def _flag_values_from(text: str) -> tuple[tuple[str, str], ...]:
    raw: list[list[str]] = json.loads(text)
    return tuple((str(pair[0]), str(pair[1])) for pair in raw)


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


def _party(name: object, tax_code: object, address: object, person: object = None) -> Party:
    return Party(
        name=_text(name),
        tax_code=_opt_text(tax_code),
        address=_opt_text(address),
        buyer_name=_opt_text(person),
    )


def invoice_from_row(
    record: dict[str, object],
    lines: Sequence[Sequence[object]],
    rates: Sequence[Sequence[object]],
) -> EInvoice:
    """The :class:`EInvoice` of one ``invoices`` row (``record`` keyed by column name)."""
    return EInvoice(
        form=_text(record["form"]),
        serial=_text(record["serial"]),
        number=_text(record["number"]),
        issue_date=date.fromisoformat(_text(record["issue_date"])),
        currency=_text(record["currency"]),
        seller=_party(record["seller_name"], record["seller_tax_code"], record["seller_address"]),
        buyer=_party(
            record["buyer_name"],
            record["buyer_tax_code"],
            record["buyer_address"],
            record["buyer_person"],
        ),
        lines=tuple(_line_from_row(row) for row in lines),
        rate_summaries=tuple(_rate_from_row(row) for row in rates),
        subtotal=_opt_dec(record["subtotal"]),
        vat_total=_opt_dec(record["vat_total"]),
        discount_total=_opt_dec(record["discount_total"]),
        total=Decimal(_text(record["total"])),
        total_in_words=_opt_text(record["total_in_words"]),
        exchange_rate=_opt_dec(record["exchange_rate"]),
        signing_date=_opt_date(record["signing_date"]),
        tax_authority_code=_opt_text(record["tax_authority_code"]),
        signature_present=int(_text(record["signature_present"])) == 1,
        kind=InvoiceKind(_text(record["kind"])),
        related_invoice=_opt_text(record["related_invoice"]),
    )


def _line_from_row(row: Sequence[object]) -> InvoiceLine:
    number = row[0]
    return InvoiceLine(
        number=None if number is None else int(_text(number)),
        name=_text(row[1]),
        unit=_opt_text(row[2]),
        quantity=_opt_dec(row[3]),
        unit_price=_opt_dec(row[4]),
        discount=_opt_dec(row[5]),
        amount=_opt_dec(row[6]),
        vat_rate=_opt_text(row[7]),
        is_discount_line=int(_text(row[8])) == 1,
    )


def _rate_from_row(row: Sequence[object]) -> RateSummary:
    return RateSummary(
        vat_rate=_text(row[0]),
        taxable_amount=Decimal(_text(row[1])),
        vat_amount=_opt_dec(row[2]),
    )


def flags_from_rows(rows: Sequence[Sequence[object]]) -> tuple[InvoiceFlag, ...]:
    """Flags from ``(code, message_key, values_json)`` rows, in stored order."""
    return tuple(
        InvoiceFlag(
            code=_text(row[0]),
            message_key=_text(row[1]),
            values=_flag_values_from(_text(row[2])),
        )
        for row in rows
    )


def stored_from_parts(
    record: dict[str, object],
    invoice: EInvoice,
    flags: tuple[InvoiceFlag, ...],
) -> StoredInvoice:
    """The :class:`StoredInvoice` for an ``invoices`` row and its parsed parts."""
    pdf_file_id = record["pdf_file_id"]
    return StoredInvoice(
        id=int(_text(record["id"])),
        file_id=int(_text(record["file_id"])),
        invoice=invoice,
        flags=flags,
        pdf_file_id=None if pdf_file_id is None else int(_text(pdf_file_id)),
        pdf_link=_text(record["pdf_link"]),
    )


def summary_from_row(row: Sequence[object], flag_codes: tuple[str, ...]) -> InvoiceSummary:
    """One list row; ``row`` follows :data:`SUMMARY_COLUMNS`."""
    pdf_file_id = row[14]
    return InvoiceSummary(
        id=int(_text(row[0])),
        file_id=int(_text(row[1])),
        form=_text(row[2]),
        serial=_text(row[3]),
        number=_text(row[4]),
        issue_date=date.fromisoformat(_text(row[5])),
        seller_name=_text(row[6]),
        seller_tax_code=_opt_text(row[7]),
        buyer_name=_text(row[8]),
        buyer_tax_code=_opt_text(row[9]),
        currency=_text(row[10]),
        subtotal=_opt_dec(row[11]),
        vat_total=_opt_dec(row[12]),
        total=Decimal(_text(row[13])),
        flag_codes=flag_codes,
        pdf_file_id=None if pdf_file_id is None else int(_text(pdf_file_id)),
    )


def sum_or_zero(value: object) -> Decimal:
    """A SQL ``SUM`` of minor units as a Decimal amount; a NULL sum is zero."""
    return _ZERO if value is None else from_minor(int(_text(value)))
