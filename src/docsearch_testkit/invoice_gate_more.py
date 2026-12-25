"""Gate invoice families, part two (M15-T35): two of the three replacement layouts.

``gate_paged``: two pages; the title, the form, serial and number on the left under it, the parties
as labelled rows, the items without rules, and on page two the totals, the words and the signature,
where the number is repeated. ``gate_stacked``: the title on the right, the form, serial and number
stacked on the left, the parties side by side with labelled rows, the items without rules, and the
totals under the table on the left. Measured once, at the gate only; rule code never reads this
module (see ``invoice_gate``). Content is never logged.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch.domain.invoice import EInvoice, Party
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn
from docsearch_testkit.invoice_page import (
    BODY_PT,
    FieldPiece,
    PageBuilder,
    PageDraft,
    fitting_size,
)
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_blocks import amount_in_words, fit_name, signature_block
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    Grid,
    date_padded,
    date_piece,
    ending_at_right,
    labelled,
    money_piece,
    total_lines,
    total_money,
)
from docsearch_testkit.invoice_real_tables import item_table

PAGED_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (LEFT + 40.0, False),
    "unit": (300.0, False),
    "qty": (360.0, True),
    "price": (430.0, True),
    "amount": (RIGHT, True),
}
PAGED_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Mô tả",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Thành tiền",
}
STACK_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (96.0, False),
    "unit": (300.0, False),
    "qty": (360.0, True),
    "price": (430.0, True),
    "amount": (RIGHT, True),
}
STACK_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Hàng hóa",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Thành tiền",
}
LEFT_WIDTH: Final = 230.0
RIGHT_COLUMN: Final = 300.0
RIGHT_WIDTH: Final = 239.0
ROW_VALUE: Final = 64.0
TOTAL_RIGHT: Final = 230.0
SELLER_FIELDS: Final = (SELLER_NAME, SELLER_TAX_CODE)
BUYER_FIELDS: Final = (BUYER_NAME, BUYER_TAX_CODE)


def address_row(
    page: PageBuilder,
    label: tuple[float, float, str],
    value: tuple[float, float],
    address: str,
    width: float,
) -> None:
    """The label of an address and its text, which wraps onto a second line when too long."""
    label_x, label_y, text = label
    value_x, value_y = value
    page.text(label_x, label_y, text, size=SMALL_PT)
    first, rest = fit_name(address, width)
    page.text(value_x, value_y, first, size=BODY_PT)
    if rest:
        page.text(value_x, value_y + ROW_PT, rest, size=BODY_PT)


def gate_paged(rng: random.Random) -> tuple[PageDraft, ...]:
    """Two pages: the title and the labelled parties, the items, then the totals on page two."""
    inv = draw_invoice(rng, Spec(rows=8))
    first = PageBuilder()
    _left_heading(first, inv)
    _labelled_parties(first, inv)
    item_table(first, 252.0, PAGED_GRID, [PAGED_HEAD], inv.lines, Style.DOT, rules="none")
    ending_at_right(first, 776.0, "Trang 1/2", size=SMALL_PT)
    second = PageBuilder()
    _tail_page(second, inv)
    return (first.build(), second.build())


def _left_heading(page: PageBuilder, inv: EInvoice) -> None:
    page.text(LEFT, 84.0, "HÓA ĐƠN BÁN HÀNG", size=13.0)
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    page.text(LEFT, 102.0, f"Mẫu số - Ký hiệu: {inv.form}{inv.serial}", form, serial, size=SMALL_PT)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    page.text(LEFT, 116.0, f"Số: {inv.number}", number, size=SMALL_PT)
    day = date_piece(inv.issue_date)
    page.text(LEFT, 130.0, f"Ngày {date_padded(inv.issue_date)}", day, size=SMALL_PT)


def _labelled_parties(page: PageBuilder, inv: EInvoice) -> None:
    seller, buyer = inv.seller, inv.buyer
    seller_code = seller.tax_code or ""
    name = FieldPiece(SELLER_NAME, seller.name, seller.name)
    labelled(page, LEFT, 152.0, "Đơn vị bán:", seller.name, name)
    tax = FieldPiece(SELLER_TAX_CODE, seller_code, seller_code)
    labelled(page, LEFT, 166.0, "Mã số thuế:", seller_code, tax)
    labelled(page, LEFT, 180.0, "Địa chỉ:", seller.address or "")
    buyer_code = buyer.tax_code or ""
    name = FieldPiece(BUYER_NAME, buyer.name, buyer.name)
    labelled(page, LEFT, 204.0, "Tên đơn vị mua:", buyer.name, name)
    tax = FieldPiece(BUYER_TAX_CODE, buyer_code, buyer_code)
    labelled(page, LEFT, 218.0, "Mã số thuế:", buyer_code, tax)
    labelled(page, LEFT, 232.0, "Địa chỉ:", buyer.address or "")


def _tail_page(page: PageBuilder, inv: EInvoice) -> None:
    repeated = FieldPiece(INVOICE_NUMBER, inv.number, inv.number, index=1)
    page.text(LEFT, 84.0, f"Số: {inv.number} (tiếp theo)", repeated, size=SMALL_PT)
    rows = (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT)),
        ("Thuế GTGT 10%", money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.DOT)),
        ("Tổng tiền thanh toán", total_money(inv.total, Style.DOT, "đ")),
    )
    cursor = total_lines(page, 120.0, LEFT, rows)
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Số tiền bằng chữ:", capital=True, below=True
    )
    signature_block(page, inv, cursor + ROW_PT, signer="", valid=False)
    ending_at_right(page, 776.0, "Trang 2/2", size=SMALL_PT)


def gate_stacked(rng: random.Random) -> tuple[PageDraft, ...]:
    """One page: the title on the right, the parties side by side, the items and the totals."""
    inv = draw_invoice(rng, Spec(rows=9, rates=("10%", "8%")))
    page = PageBuilder()
    right_text(page, RIGHT, 84.0, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", size=13.0)
    day = date_piece(inv.issue_date)
    right_text(page, RIGHT, 102.0, f"Ngày {date_padded(inv.issue_date)}", day, size=10.0)
    _stacked_ids(page, inv)
    _beside(page, LEFT, 176.0, "Bên bán:", inv.seller, fields=SELLER_FIELDS, width=LEFT_WIDTH)
    _beside(
        page, RIGHT_COLUMN, 176.0, "Khách mua:", inv.buyer, fields=BUYER_FIELDS, width=RIGHT_WIDTH
    )
    end = item_table(page, 268.0, STACK_GRID, [STACK_HEAD], inv.lines, Style.COMMA, rules="none")
    _left_totals(page, inv, end + ROW_PT)
    return (page.build(),)


def _stacked_ids(page: PageBuilder, inv: EInvoice) -> None:
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    page.text(LEFT, 120.0, f"Mẫu số: {inv.form}", form, size=SMALL_PT)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    page.text(LEFT, 134.0, f"Ký hiệu: {inv.serial}", serial, size=SMALL_PT)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    page.text(LEFT, 148.0, f"Số: {inv.number}", number, size=SMALL_PT)


def _beside(
    page: PageBuilder,
    x: float,
    top: float,
    heading: str,
    party: Party,
    *,
    fields: tuple[str, str],
    width: float,
) -> None:
    """A heading, then the name, the tax code and the address, each label before its value."""
    page.text(x, top, heading, size=SMALL_PT)
    name_field, tax_field = fields
    name = party.name
    page.text(x, top + 16.0, "Tên đơn vị:", size=SMALL_PT)
    name_piece = FieldPiece(name_field, name, name)
    page.text(x, top + 30.0, name, name_piece, size=fitting_size(name, width, BODY_PT))
    code = party.tax_code or ""
    tax_piece = FieldPiece(tax_field, code, code)
    _row(page, x, top + 46.0, "Mã số thuế:", code, tax_piece, width=width)
    address = (x, top + 62.0, "Địa chỉ:")
    address_row(page, address, (x + ROW_VALUE, top + 62.0), party.address or "", width - ROW_VALUE)


def _row(
    page: PageBuilder,
    x: float,
    baseline: float,
    label: str,
    value: str,
    *fields: FieldPiece,
    width: float,
) -> None:
    """A label at ``x`` and its value after it, shrunk to fit the width of the column."""
    page.text(x, baseline, label, size=SMALL_PT)
    size = fitting_size(value, width - ROW_VALUE, BODY_PT)
    page.text(x + ROW_VALUE, baseline, value, *fields, size=size)


def _left_totals(page: PageBuilder, inv: EInvoice, top: float) -> None:
    rows = (
        ("Tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.COMMA)),
        ("Tiền thuế GTGT", money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.COMMA)),
        ("Tổng thanh toán", total_money(inv.total, Style.COMMA, "đồng")),
    )
    cursor = top
    for label, (text, *fields) in rows:
        page.text(LEFT, cursor, label)
        right_text(page, TOTAL_RIGHT, cursor, text, *fields)
        cursor += ROW_PT
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Tổng tiền bằng chữ:", capital=False, stop=True, below=True
    )
    signature_block(page, inv, cursor + ROW_PT, signer="", valid=False)
