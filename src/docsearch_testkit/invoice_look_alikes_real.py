"""Look-alikes of the realistic invoices (M15-T32): papers that mention invoices but are not one.

A list of invoices (``BẢNG KÊ HÓA ĐƠN``) with the serial and number, the date, the seller's tax code
and the amount of each invoice, under a table heading; a sales voucher (``CHỨNG TỪ BÁN HÀNG``)
with both tax codes, an item table and a total; and the minutes of an adjustment (``BIÊN BẢN
ĐIỀU CHỈNH HÓA ĐƠN``) that name both parties with their addresses and tax codes and the invoice
they change. None has a type or a field, so a rule that fires on the words alone is measured as
wrong. Names, codes and amounts come from the fictional lists and builders of ``einvoice_build``.
Content is never logged.
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Final

from docsearch_testkit.invoice_content import Spec, Style, draw_invoice
from docsearch_testkit.invoice_page import PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    TITLE_PT,
    centred,
    date_padded,
    money_parts,
)

LIST_ROWS: Final[int] = 5
LIST_TOP: Final[float] = 140.0
SERIAL_X: Final[float] = 84.0
DATE_X: Final[float] = 190.0
TAX_X: Final[float] = 300.0
VOUCHER_TOP: Final[float] = 130.0


def list_of_invoices(rng: random.Random) -> tuple[PageDraft, ...]:
    """A list of invoices: a table heading, then serial and number, date, seller tax code and
    amount on each line, then the sum."""
    page = PageBuilder()
    centred(page, 90.0, "BẢNG KÊ HÓA ĐƠN", size=TITLE_PT)
    page.text(LEFT, 110.0, "Kèm theo tờ khai, các hóa đơn sau đây:", size=SMALL_PT)
    _list_heading(page, LIST_TOP - ROW_PT)
    cursor = LIST_TOP
    total = Decimal(0)
    for index in range(1, LIST_ROWS + 1):
        inv = draw_invoice(rng, Spec(rows=3))
        amount, _ = money_parts(inv.total, Style.DOT, "đồng")
        total += inv.total
        page.text(LEFT, cursor, str(index), size=SMALL_PT)
        page.text(SERIAL_X, cursor, f"{inv.serial} {inv.number}", size=SMALL_PT)
        page.text(DATE_X, cursor, date_padded(inv.issue_date), size=SMALL_PT)
        page.text(TAX_X, cursor, f"MST {inv.seller.tax_code or ''}", size=SMALL_PT)
        right_text(page, RIGHT, cursor, amount, size=SMALL_PT)
        cursor += ROW_PT
    total_text, _ = money_parts(total, Style.DOT, "đồng")
    right_text(page, RIGHT, cursor + ROW_PT, f"Tổng cộng: {total_text}", size=SMALL_PT)
    return (page.build(),)


def _list_heading(page: PageBuilder, top: float) -> None:
    """The table heading of the list: the column names, the amount column at the right."""
    page.text(LEFT, top, "STT", size=SMALL_PT)
    page.text(SERIAL_X, top, "Ký hiệu - Số", size=SMALL_PT)
    page.text(DATE_X, top, "Ngày", size=SMALL_PT)
    page.text(TAX_X, top, "Mã số thuế người bán", size=SMALL_PT)
    right_text(page, RIGHT, top, "Thành tiền", size=SMALL_PT)


def sales_voucher(rng: random.Random) -> tuple[PageDraft, ...]:
    """A sales voucher: both parties with tax codes, an item table, a total and the signatures."""
    inv = draw_invoice(rng, Spec(rows=3))
    page = PageBuilder()
    centred(page, 96.0, "CHỨNG TỪ BÁN HÀNG", size=TITLE_PT)
    lines = (
        f"Đơn vị bán: {inv.seller.name}, mã số thuế {inv.seller.tax_code or ''}",
        f"Khách hàng: {inv.buyer.name}, mã số thuế {inv.buyer.tax_code or ''}",
        "Hình thức thanh toán: chuyển khoản trong năm ngày",
    )
    cursor = VOUCHER_TOP
    for text in lines:
        page.text(LEFT, cursor, text, size=SMALL_PT)
        cursor += ROW_PT
    page.text(LEFT, cursor + ROW_PT, "STT", size=SMALL_PT)
    page.text(84.0, cursor + ROW_PT, "Tên hàng hóa, dịch vụ", size=SMALL_PT)
    right_text(page, RIGHT, cursor + ROW_PT, "Thành tiền", size=SMALL_PT)
    cursor += 2 * ROW_PT
    for index, line in enumerate(inv.lines, start=1):
        page.text(LEFT, cursor, str(index), size=SMALL_PT)
        page.text(84.0, cursor, line.name, size=SMALL_PT)
        amount, _ = money_parts(line.amount or Decimal(0), Style.DOT)
        right_text(page, RIGHT, cursor, amount, size=SMALL_PT)
        cursor += ROW_PT
    total_text, _ = money_parts(inv.total, Style.DOT, "đồng")
    page.text(LEFT, cursor + ROW_PT, f"Tổng tiền: {total_text}")
    page.text(LEFT, cursor + 3 * ROW_PT, "Người mua ký          Người bán ký", size=SMALL_PT)
    return (page.build(),)


def adjustment_minutes(rng: random.Random) -> tuple[PageDraft, ...]:
    """Minutes that adjust an invoice: both parties with address and tax code, the invoice."""
    inv = draw_invoice(rng, Spec(rows=3))
    page = PageBuilder()
    centred(page, 96.0, "BIÊN BẢN ĐIỀU CHỈNH HÓA ĐƠN", size=TITLE_PT)
    lines = (
        f"Bên bán: {inv.seller.name}",
        f"Địa chỉ: {inv.seller.address or ''}, mã số thuế {inv.seller.tax_code or ''}",
        f"Bên mua: {inv.buyer.name}",
        f"Địa chỉ: {inv.buyer.address or ''}, mã số thuế {inv.buyer.tax_code or ''}",
        f"Hóa đơn điều chỉnh: ký hiệu {inv.serial}, số {inv.number}, "
        f"ngày {date_padded(inv.issue_date)}",
        "Lý do: điều chỉnh tên hàng hóa trên hóa đơn đã lập.",
        "Hai bên thống nhất nội dung điều chỉnh trên.",
    )
    cursor = 130.0
    for text in lines:
        page.text(LEFT, cursor, text, size=SMALL_PT)
        cursor += ROW_PT
    page.text(LEFT, cursor + ROW_PT, "Đại diện bên bán          Đại diện bên mua", size=SMALL_PT)
    return (page.build(),)


REAL_LOOK_ALIKE_LAYOUTS: Final = (list_of_invoices, sales_voucher, adjustment_minutes)
