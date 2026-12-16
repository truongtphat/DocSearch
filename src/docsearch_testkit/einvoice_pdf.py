"""The readable one-page PDF of a synthetic e-invoice (M13-T02).

Form, serial and number, the parties, the item lines, the tax summary and the totals, one line
of text per row (``pdf_bytes`` does not wrap). Byte-identical for the same invoice. Content is
fictional and is never logged.
"""

from __future__ import annotations

import textwrap
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceLine, Party
from docsearch_testkit.pdf_bytes import text_pdf_bytes

PAGE_WIDTH = 70


def _money(value: Decimal | None, currency: str) -> str:
    if value is None:
        return "-"
    return f"{value:,.2f}" if currency != "VND" else f"{value:,}"


def _party_lines(title: str, party: Party) -> list[str]:
    lines = [title, f"Tên: {party.name}"]
    if party.tax_code is not None:
        lines.append(f"Mã số thuế / CCCD: {party.tax_code}")
    if party.address is not None:
        lines.append(f"Địa chỉ: {party.address}")
    if party.buyer_name is not None:
        lines.append(f"Người mua hàng: {party.buyer_name}")
    return lines


def _item_line(item: InvoiceLine, currency: str) -> str:
    qty = "-" if item.quantity is None else f"{item.quantity.normalize():f}"
    price = _money(item.unit_price, currency)
    amount = _money(item.amount, currency)
    return f"{item.number or '-'} | {item.name} | {qty} | {price} | {item.vat_rate} | {amount}"


def _totals_lines(inv: EInvoice) -> list[str]:
    rows = [
        f"Cộng tiền hàng: {_money(inv.subtotal, inv.currency)} {inv.currency}",
        f"Tiền thuế GTGT: {_money(inv.vat_total, inv.currency)} {inv.currency}",
        f"Chiết khấu: {_money(inv.discount_total, inv.currency)} {inv.currency}",
        f"Tổng tiền thanh toán: {_money(inv.total, inv.currency)} {inv.currency}",
        f"Bằng chữ: {inv.total_in_words or '-'}",
    ]
    for rate in inv.rate_summaries:
        vat = _money(rate.vat_amount, inv.currency)
        base = _money(rate.taxable_amount, inv.currency)
        rows.append(f"Thuế suất {rate.vat_rate}: {base} / {vat}")
    return rows


def invoice_lines(inv: EInvoice) -> list[str]:
    """All text rows of the page, top to bottom; a row longer than the width is wrapped."""
    head = [
        "HÓA ĐƠN GIÁ TRỊ GIA TĂNG (THỬ NGHIỆM)",
        f"Ký hiệu: {inv.serial}   Số: {inv.number}   Mẫu số: {inv.form}",
        f"Ngày lập: {inv.issue_date.isoformat()}   Tiền tệ: {inv.currency}",
    ]
    parties = _party_lines("Người bán", inv.seller) + _party_lines("Người mua", inv.buyer)
    items = ["STT | Tên hàng hóa | SL | Đơn giá | Thuế | Thành tiền"]
    items += [_item_line(item, inv.currency) for item in inv.lines]
    rows = head + parties + items + _totals_lines(inv)
    return [part for row in rows for part in textwrap.wrap(row, PAGE_WIDTH) or [""]]


def invoice_pdf_bytes(inv: EInvoice) -> bytes:
    """One A4 page with the readable invoice."""
    return text_pdf_bytes([invoice_lines(inv)])
