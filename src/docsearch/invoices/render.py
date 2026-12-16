"""Render one e-invoice as the plain text that is indexed (M13-T06, D-085).

The text holds what a person searches for: the form, serial and number, the date, the seller
and buyer (name, tax code, address), one line per item, the totals and the total in words.
Nothing from the signature is written. Amounts use ``.`` as the thousands separator and ``,``
before a fraction, as Vietnamese invoices do, so the finance tokenizer reads them (``26.395.600``).
"""

from __future__ import annotations

import unicodedata
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceLine, Party

_TITLE = "Hóa đơn điện tử"
_SEP = " · "
_TIMES = "\u00d7"  # the multiplication sign, written as an escape so the source stays ASCII


def render_text(invoice: EInvoice) -> str:
    """The indexed text of ``invoice``: one NFC string, one line per fact, in a fixed order."""
    lines = [
        _TITLE,
        _SEP.join(
            (
                f"Ký hiệu mẫu số {invoice.form}",
                f"Ký hiệu {invoice.serial}",
                f"Số {invoice.number}",
            )
        ),
        f"Ngày {invoice.issue_date.strftime('%d/%m/%Y')}",
        *_party_lines("Bên bán", invoice.seller),
        *_party_lines("Bên mua", invoice.buyer),
        *(_item_line(item) for item in invoice.lines),
        *_total_lines(invoice),
    ]
    return unicodedata.normalize("NFC", "\n".join(lines))


def format_amount(value: Decimal) -> str:
    """``26395600`` as ``26.395.600``; a fraction follows a comma (``1.234,5``)."""
    whole, _, fraction = f"{value:f}".partition(".")
    sign = "-" if whole.startswith("-") else ""
    grouped = f"{int(whole.lstrip('-')):,}".replace(",", ".")
    fraction = fraction.rstrip("0")
    return f"{sign}{grouped},{fraction}" if fraction else f"{sign}{grouped}"


def _optional_amount(value: Decimal | None) -> str:
    return "" if value is None else format_amount(value)


def _present(sep: str, *parts: str) -> str:
    """The non-empty parts joined by ``sep``."""
    return sep.join(part for part in parts if part)


def _party_lines(label: str, party: Party) -> list[str]:
    head = f"{label}: {party.name}"
    if party.tax_code:
        head += f"{_SEP}MST {party.tax_code}"
    lines = [head]
    if party.address:
        lines.append(f"Địa chỉ: {party.address}")
    return lines


def _item_line(item: InvoiceLine) -> str:
    head = item.name if item.number is None else f"{item.number}. {item.name}"
    segments = [head, _calculation(item)]
    if item.vat_rate:
        segments.append(item.vat_rate)
    return _SEP.join(segment for segment in segments if segment)


def _calculation(item: InvoiceLine) -> str:
    """``<qty> <unit> \\u00d7 <unit price> = <amount>``; an absent part is left out."""
    quantity = _present(" ", _optional_amount(item.quantity), item.unit or "")
    text = _present(f" {_TIMES} ", quantity, _optional_amount(item.unit_price))
    amount = _optional_amount(item.amount)
    if not amount:
        return text
    return f"{text} = {amount}" if text else amount


def _total_lines(invoice: EInvoice) -> list[str]:
    lines: list[str] = []
    if invoice.subtotal is not None:
        lines.append(f"Cộng tiền hàng {format_amount(invoice.subtotal)}")
    if invoice.vat_total is not None:
        lines.append(f"Thuế GTGT {format_amount(invoice.vat_total)}")
    lines.append(f"Tổng cộng {format_amount(invoice.total)} {invoice.currency}")
    if invoice.total_in_words:
        lines.append(invoice.total_in_words)
    return lines
