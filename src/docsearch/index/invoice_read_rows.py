"""Read side of the invoice tables: rows to domain objects (M13-T05, M15-T28).

Amounts are read back with ``Decimal(text)``; never float. ``sum_or_zero`` turns a SQL sum of
minor units back into an amount. The write side is in ``invoice_rows``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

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
from docsearch.index.invoice_keys import from_minor

_ZERO = Decimal(0)


def _text(value: object) -> str:
    return str(value)


def _opt_text(value: object) -> str | None:
    return None if value is None else str(value)


def _opt_dec(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _opt_date(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))


def _flag_values_from(text: str) -> tuple[tuple[str, str], ...]:
    raw: list[list[str]] = json.loads(text)
    return tuple((str(pair[0]), str(pair[1])) for pair in raw)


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
