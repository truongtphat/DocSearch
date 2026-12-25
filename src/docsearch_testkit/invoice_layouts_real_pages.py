"""Realistic tuning invoices, third part (M15-T32): an exempt invoice and two two-page invoices.

``exempt_mix``: a VAT-exempt invoice with a copy line, the authority line, a full grid and zero
VAT. ``two_pages_repeat``: twelve items over two pages; the table heading is repeated at the top
of the second page, where the summary, the total and the payment form stand. ``two_pages_plain``:
a boxed number, a dotted tax line and a buyer's name that wraps because it does not fit its
column; six items over two pages with a full grid. Feature checks are in ``tests/unit/testkit``.
Values come from ``draw_invoice``. Content is never logged.
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn
from docsearch_testkit.invoice_layouts_real import BUYER_TAIL, stacked_ids
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_blocks import (
    NAME_WIDTH,
    amount_in_words,
    fit_name,
    joined_ids,
    lookup_line,
    party_block,
    payment_line,
    signature_block,
    value_piece,
)
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    SUMMARY_LABEL_X,
    TITLE_PT,
    VALUE_GAP,
    Grid,
    centred,
    date_padded,
    date_piece,
    labelled,
    money_piece,
    rate_table,
    total_lines,
    total_money,
)
from docsearch_testkit.invoice_real_tables import (
    item_table,
)

EXEMPT_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (400.0, True),
    "rate": (420.0, False),
    "amount": (RIGHT, True),
}
EXEMPT_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa, dịch vụ",
    "qty": "SL",
    "price": "Đơn giá",
    "rate": "Thuế suất",
    "amount": "Thành tiền",
}
REPEAT_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (392.0, True),
    "rate": (430.0, False),
    "amount": (RIGHT, True),
}
REPEAT_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Hàng hóa, dịch vụ",
    "qty": "SL",
    "price": "Đơn giá",
    "rate": "Thuế suất",
    "amount": "Thành tiền",
}
REPEAT_SECOND: Final[dict[str, str]] = {"price": "(VND)"}
REPEAT_ROWS: Final = 12
FIRST_PAGE_ROWS: Final = 5
PLAIN_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (400.0, True),
    "amount": (RIGHT, True),
}
PLAIN_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa, dịch vụ",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Thành tiền",
}
PLAIN_ENGLISH: Final[dict[str, str]] = {
    "no": "(No.)",
    "name": "(Description)",
    "qty": "(Qty)",
    "price": "(Unit price)",
    "amount": "(Amount)",
}
PLAIN_INDEX: Final[dict[str, str]] = {
    "no": "(1)",
    "name": "(2)",
    "qty": "(3)",
    "price": "(4)",
    "amount": "(5)",
}
VALUE_X: Final[float] = LEFT + VALUE_GAP
BOX_LEFT: Final[float] = RIGHT - 120.0


def _box_number(page: PageBuilder, inv: EInvoice, top: float) -> None:
    """The number in a box, its label above the box."""
    right_text(page, RIGHT, top, "Số (No.)", size=SMALL_PT)
    page.box(BOX_LEFT, top + 4.0, RIGHT, top + 26.0)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    right_text(page, RIGHT - 6.0, top + 19.0, inv.number, number)


def exempt_mix(rng: random.Random) -> tuple[PageDraft, ...]:
    """A VAT-exempt invoice: copy line, authority line, form and serial, a full grid, zero VAT."""
    inv = draw_invoice(rng, Spec(rows=3, rates=("KCT",)))
    seller = replace(inv.seller, name=inv.seller.name.upper())
    page = PageBuilder()
    centred(page, 84, "HÓA ĐƠN BÁN HÀNG", size=TITLE_PT)
    centred(page, 100, "(Bản thể hiện của hóa đơn điện tử)", size=SMALL_PT)
    centred(page, 114, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    page.text(LEFT, 130.0, seller.name, value_piece(SELLER_NAME, seller.name))
    labelled(page, LEFT, 144.0, "Địa chỉ", seller.address or "")
    code = seller.tax_code or ""
    labelled(page, LEFT, 158.0, "Mã số thuế", code, value_piece(SELLER_TAX_CODE, code))
    authority = drawn(inv.tax_authority_code, "authority code")
    page.text(LEFT, 172.0, f"Mã của cơ quan thuế: {authority}", size=SMALL_PT)
    page.text(
        LEFT, 186.0, f"Mẫu: {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form), size=SMALL_PT
    )
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    page.text(300.0, 186.0, f"Ký hiệu: {inv.serial}", serial, size=SMALL_PT)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    labelled(page, LEFT, 200.0, "Số (No.)", inv.number, number)
    cursor = party_block(
        page, LEFT, 220.0, "Người mua hàng", inv.buyer, (BUYER_NAME, BUYER_TAX_CODE)
    )
    cursor = item_table(
        page, cursor + ROW_PT, EXEMPT_GRID, (EXEMPT_HEAD,), inv.lines, Style.DOT, rules="full"
    )
    rows = (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT)),
        ("Tiền thuế GTGT", money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.DOT)),
        ("Tổng tiền thanh toán", money_piece(TOTAL, inv.total, Style.DOT)),
    )
    cursor = total_lines(page, cursor + ROW_PT, SUMMARY_LABEL_X, rows)
    cursor = amount_in_words(page, inv, cursor + ROW_PT, "Số tiền viết bằng chữ:", capital=True)
    payment_line(page, LEFT, cursor + ROW_PT)
    signature_block(page, inv, cursor + 3 * ROW_PT, signer="", valid=False)
    return (page.build(),)


def _repeat_first_page(inv: EInvoice) -> PageBuilder:
    """Page one: the heading block, the parties and the first items."""
    first = PageBuilder()
    centred(first, 84, "HÓA ĐƠN", size=TITLE_PT)
    centred(first, 100, "GIÁ TRỊ GIA TĂNG")
    stacked_ids(first, inv)
    centred(first, 114, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    cursor = party_block(
        first, LEFT, 130.0, "Tên người bán", inv.seller, (SELLER_NAME, SELLER_TAX_CODE)
    )
    cursor = party_block(
        first, LEFT, cursor + ROW_PT, "Người mua hàng", inv.buyer, (BUYER_NAME, BUYER_TAX_CODE)
    )
    item_table(
        first,
        cursor + ROW_PT,
        REPEAT_GRID,
        (REPEAT_HEAD, REPEAT_SECOND),
        inv.lines[:FIRST_PAGE_ROWS],
        Style.DOT,
        rules="horizontal",
    )
    return first


def two_pages_repeat(rng: random.Random) -> tuple[PageDraft, ...]:
    """Twelve items over two pages; the heading is repeated on page two with the summary."""
    inv = draw_invoice(rng, Spec(rows=REPEAT_ROWS, rates=("10%", "8%")))
    first = _repeat_first_page(inv)
    second = PageBuilder()
    cursor = item_table(
        second,
        84.0,
        REPEAT_GRID,
        (REPEAT_HEAD, REPEAT_SECOND),
        inv.lines[FIRST_PAGE_ROWS:],
        Style.DOT,
        rules="horizontal",
    )
    cursor = rate_table(second, cursor + ROW_PT, inv, Style.DOT)
    total = total_money(inv.total, Style.DOT, "đồng")
    cursor = total_lines(
        second, cursor + ROW_PT, SUMMARY_LABEL_X, (("Tổng cộng tiền thanh toán", total),)
    )
    cursor = amount_in_words(second, inv, cursor + ROW_PT, "Tổng tiền bằng chữ", capital=True)
    payment_line(second, LEFT, cursor + ROW_PT)
    signature_block(second, inv, cursor + 3 * ROW_PT, signer="", valid=False)
    return (first.build(), second.build())


def two_pages_plain(rng: random.Random) -> tuple[PageDraft, ...]:
    """A boxed number, a dotted tax line, a buyer's name that wraps; two pages, heading repeated."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("8%",)))
    first = PageBuilder()
    centred(first, 84, "HÓA ĐƠN", size=TITLE_PT)
    joined_ids(first, inv, RIGHT, 84.0)
    _box_number(first, inv, 100.0)
    labelled(
        first, LEFT, 112.0, "Ngày lập", date_padded(inv.issue_date), date_piece(inv.issue_date)
    )
    seller = inv.seller
    first.text(LEFT, 140.0, seller.name, value_piece(SELLER_NAME, seller.name))
    code = seller.tax_code or ""
    dotted = f"Mã số thuế: ........ {code}"
    first.text(LEFT, 154.0, dotted, value_piece(SELLER_TAX_CODE, code))
    labelled(first, LEFT, 168.0, "Địa chỉ", seller.address or "")
    first.text(LEFT, 190.0, "Tên đơn vị", size=SMALL_PT)
    buyer = f"{inv.buyer.name}{BUYER_TAIL}"
    head, tail = fit_name(buyer, NAME_WIDTH)
    first.text(VALUE_X, 190.0, head, FieldPiece(BUYER_NAME, buyer, head))
    first.text(VALUE_X, 204.0, tail)
    buyer_code = inv.buyer.tax_code or ""
    labelled(first, LEFT, 222.0, "Mã số thuế", buyer_code, value_piece(BUYER_TAX_CODE, buyer_code))
    labelled(first, LEFT, 236.0, "Địa chỉ", inv.buyer.address or "")
    cursor = item_table(
        first,
        258.0,
        PLAIN_GRID,
        (PLAIN_HEAD, PLAIN_ENGLISH, PLAIN_INDEX),
        inv.lines[:3],
        Style.COMMA,
        rules="full",
    )
    second = PageBuilder()
    cursor = item_table(
        second, 84.0, PLAIN_GRID, (PLAIN_HEAD,), inv.lines[3:], Style.COMMA, rules="full"
    )
    note = f"Ghi chú: hóa đơn gồm hai trang, ngày {date_padded(inv.issue_date)}."
    second.text(LEFT, cursor + ROW_PT, note, size=SMALL_PT)
    rows = (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.COMMA)),
        (
            "Tiền thuế GTGT (8%)",
            money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.COMMA),
        ),
        ("Tổng cộng tiền thanh toán", money_piece(TOTAL, inv.total, Style.COMMA)),
    )
    cursor = total_lines(second, cursor + 3 * ROW_PT, SUMMARY_LABEL_X, rows)
    cursor = amount_in_words(second, inv, cursor + ROW_PT, "Số tiền viết bằng chữ:", capital=False)
    lookup_line(second, LEFT, cursor + ROW_PT)
    signature_block(second, inv, cursor + 3 * ROW_PT, signer="", valid=False)
    return (first.build(), second.build())


REAL_LAYOUTS_THIRD: Final = (exempt_mix, two_pages_repeat, two_pages_plain)
