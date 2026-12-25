"""Realistic tuning invoices, fourth part (M15-T32): side by side parties and a single item.

``stacked_amounts``: the two parties side by side under one heading line, a dotted tax line, and
totals with right-aligned labels and the amounts to their right, a full grid. ``bank_lines``: a
logo box beside the title, a bilingual date, parties side by side, the bank line, horizontal
table lines, a summary by rate and the three numbers of the totals. ``label_grid``: a VAT-exempt
invoice with one item, the seller above the title, English labels and a backslash for the VAT.
Feature checks are in ``tests/unit/testkit``. Values come from ``draw_invoice``. Content is never
logged.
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
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn
from docsearch_testkit.invoice_layouts_real import ACCOUNT_TEXT, BUYER_TAIL, PHONE_TEXT
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT
from docsearch_testkit.invoice_real_blocks import (
    amount_in_words,
    joined_ids,
    number_label,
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
    Grid,
    bilingual_date,
    centred,
    date_padded,
    date_piece,
    ending_at_right,
    english_code,
    labelled,
    money_piece,
    three_numbers,
    total_lines,
    total_money,
)
from docsearch_testkit.invoice_real_tables import (
    item_table,
    right_label_rows,
)

PARTY_X: Final = 300.0
RIGHT_LABEL_END: Final = 430.0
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
LOGO_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "unit": (262.0, False),
    "qty": (330.0, True),
    "price": (400.0, True),
    "amount": (RIGHT, True),
}
BANK_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Hàng hóa, dịch vụ",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Thành tiền",
}
LABEL_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (392.0, True),
    "rate": (430.0, False),
    "amount": (RIGHT, True),
}
LABEL_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa, dịch vụ",
    "qty": "SL",
    "price": "Đơn giá",
    "rate": "Thuế suất",
    "amount": "Thành tiền",
}
SECOND_NAMES: Final[dict[int, str]] = {1: "bản quyền sử dụng năm 2026"}
BANK_LINE: Final = f"Số tài khoản: {ACCOUNT_TEXT} tại Ngân hàng Thử Nghiệm"


def _parties_side_by_side(page: PageBuilder, inv: EInvoice, seller: str) -> None:
    """Two columns under one heading line: the seller at the left margin, the buyer at PARTY_X."""
    page.text(LEFT, 116.0, "Đơn vị bán hàng", size=SMALL_PT)
    page.text(PARTY_X, 116.0, "Người mua hàng", size=SMALL_PT)
    page.text(LEFT, 130.0, seller, value_piece(SELLER_NAME, seller), size=SMALL_PT)
    page.text(
        PARTY_X, 130.0, inv.buyer.name, value_piece(BUYER_NAME, inv.buyer.name), size=SMALL_PT
    )
    seller_code = inv.seller.tax_code or ""
    page.text(LEFT, 144.0, f"Địa chỉ: {inv.seller.address}", size=SMALL_PT)
    page.text(
        LEFT,
        158.0,
        f"Mã số thuế: {seller_code}",
        value_piece(SELLER_TAX_CODE, seller_code),
        size=SMALL_PT,
    )
    page.text(LEFT, 172.0, f"Điện thoại: {PHONE_TEXT}", size=SMALL_PT)
    page.text(LEFT, 186.0, BANK_LINE, size=SMALL_PT)
    buyer_code = inv.buyer.tax_code or ""
    page.text(PARTY_X, 144.0, f"Địa chỉ: {inv.buyer.address}", size=SMALL_PT)
    page.text(
        PARTY_X,
        158.0,
        f"Mã số thuế: {buyer_code}",
        value_piece(BUYER_TAX_CODE, buyer_code),
        size=SMALL_PT,
    )


def stacked_amounts(rng: random.Random) -> tuple[PageDraft, ...]:
    """Parties side by side, a full grid, and totals with right-aligned labels."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%",)))
    page = PageBuilder()
    centred(page, 84, "HÓA ĐƠN", size=TITLE_PT)
    joined_ids(page, inv, RIGHT, 84.0)
    number_label(page, inv, RIGHT, 98.0)
    centred(page, 100, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    seller = inv.seller.name
    _parties_side_by_side(page, inv, seller)
    cursor = item_table(page, 218.0, PLAIN_GRID, (PLAIN_HEAD,), inv.lines, Style.DOT, rules="full")
    rows = (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT)),
        (
            "Tiền thuế GTGT (10%)",
            money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.DOT),
        ),
        ("Tổng cộng tiền thanh toán", total_money(inv.total, Style.DOT, "đ")),
    )
    cursor = right_label_rows(page, cursor + ROW_PT, RIGHT_LABEL_END, rows)
    cursor = amount_in_words(page, inv, cursor + ROW_PT, "Bằng chữ:", capital=True)
    signature_block(page, inv, cursor + ROW_PT, signer=seller, valid=True)
    return (page.build(),)


def _bank_header(page: PageBuilder, inv: EInvoice) -> None:
    """The logo box, the title beside it, the bilingual date and the form ids on the right."""
    page.box(LEFT, 60.0, 126.0, 110.0)
    page.text(LEFT + 20.0, 88.0, "LOGO", size=SMALL_PT)
    page.text(140.0, 84.0, "HÓA ĐƠN", size=TITLE_PT)
    day = bilingual_date(inv.issue_date)
    page.text(140.0, 100.0, f"Ngày (Date) {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    joined_ids(page, inv, RIGHT, 84.0)
    number_label(page, inv, RIGHT, 98.0)


def _bank_parties(page: PageBuilder, inv: EInvoice) -> None:
    """Two columns: the seller at the left with its phone and bank line, the buyer at PARTY_X."""
    seller_code = inv.seller.tax_code or ""
    buyer_code = inv.buyer.tax_code or ""
    page.text(LEFT, 130.0, "Đơn vị bán hàng", size=SMALL_PT)
    page.text(LEFT, 144.0, inv.seller.name, value_piece(SELLER_NAME, inv.seller.name))
    page.text(LEFT, 158.0, f"Địa chỉ: {inv.seller.address}", size=SMALL_PT)
    page.text(
        LEFT,
        172.0,
        f"Mã số thuế: ........ {seller_code}",
        value_piece(SELLER_TAX_CODE, seller_code),
    )
    page.text(LEFT, 186.0, f"Điện thoại: {PHONE_TEXT}", size=SMALL_PT)
    page.text(LEFT, 200.0, BANK_LINE, size=SMALL_PT)
    page.text(PARTY_X, 130.0, "Đơn vị mua hàng", size=SMALL_PT)
    page.text(
        PARTY_X, 144.0, inv.buyer.name, value_piece(BUYER_NAME, inv.buyer.name), size=SMALL_PT
    )
    page.text(PARTY_X, 158.0, f"Địa chỉ: {inv.buyer.address}", size=SMALL_PT)
    page.text(
        PARTY_X,
        172.0,
        f"Mã số thuế: {buyer_code}",
        value_piece(BUYER_TAX_CODE, buyer_code),
        size=SMALL_PT,
    )


def bank_lines(rng: random.Random) -> tuple[PageDraft, ...]:
    """A logo beside the title, parties side by side, horizontal table lines, a rate summary."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%", "5%")))
    page = PageBuilder()
    _bank_header(page, inv)
    _bank_parties(page, inv)
    cursor = item_table(
        page, 226.0, LOGO_GRID, (BANK_HEAD,), inv.lines, Style.SPACE, rules="horizontal"
    )
    cursor = three_numbers(page, cursor + ROW_PT, inv, Style.SPACE, "VND")
    payment_line(page, LEFT, cursor + ROW_PT)
    cursor = amount_in_words(page, inv, cursor + 2 * ROW_PT, "Số tiền viết bằng chữ:", capital=True)
    signature_block(page, inv, cursor + ROW_PT, signer=inv.seller.name, valid=True)
    return (page.build(),)


def _label_header(page: PageBuilder, inv: EInvoice) -> None:
    """The seller above the title with its English tax-code label, then the series and number."""
    seller = inv.seller
    page.text(LEFT, 72.0, seller.name, value_piece(SELLER_NAME, seller.name))
    labelled(page, LEFT, 86.0, "Địa chỉ", seller.address or "")
    seller_code = seller.tax_code or ""
    english_code(page, 100.0, seller_code, value_piece(SELLER_TAX_CODE, seller_code))
    centred(page, 140.0, "HÓA ĐƠN", size=TITLE_PT)
    centred(page, 154.0, "(VAT INVOICE)", size=SMALL_PT)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    labelled(page, LEFT, 172.0, "Ký hiệu (Series)", inv.serial, serial)
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    labelled(page, 300.0, 172.0, "Mẫu số", inv.form, form)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    labelled(page, LEFT, 186.0, "Số (No.)", inv.number, number)
    labelled(
        page, 300.0, 186.0, "Ngày lập", date_padded(inv.issue_date), date_piece(inv.issue_date)
    )


def label_grid(rng: random.Random) -> tuple[PageDraft, ...]:
    """A VAT-exempt invoice with one item: a letterhead, English labels, a backslash for VAT."""
    inv = draw_invoice(rng, Spec(rows=1, rates=("KCT",)))
    page = PageBuilder()
    _label_header(page, inv)
    buyer = replace(inv.buyer, name=f"{inv.buyer.name}{BUYER_TAIL}")
    page.text(LEFT, 204.0, "Họ tên người mua hàng", size=SMALL_PT)
    page.text(LEFT, 218.0, buyer.name, value_piece(BUYER_NAME, buyer.name))
    page.text(LEFT, 232.0, "Địa chỉ", size=SMALL_PT)
    page.text(200.0, 232.0, buyer.address or "")
    cursor = item_table(
        page,
        254.0,
        LABEL_GRID,
        (LABEL_HEAD,),
        inv.lines,
        Style.DOT,
        rules="full",
        seconds=SECOND_NAMES,
    )
    subtotal = money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT)
    cursor = total_lines(page, cursor + ROW_PT, SUMMARY_LABEL_X, (("Cộng tiền hàng", subtotal),))
    page.text(SUMMARY_LABEL_X, cursor, "Tiền thuế GTGT")
    ending_at_right(page, cursor, "\\")
    total = money_piece(TOTAL, inv.total, Style.DOT)
    cursor = total_lines(
        page, cursor + ROW_PT, SUMMARY_LABEL_X, (("Tổng cộng tiền thanh toán", total),)
    )
    cursor = amount_in_words(page, inv, cursor + ROW_PT, "Số tiền bằng chữ:", capital=True)
    signature_block(page, inv, cursor + ROW_PT, signer="", valid=False)
    return (page.build(),)


REAL_LAYOUTS_LAST: Final = (stacked_amounts, bank_lines, label_grid)
