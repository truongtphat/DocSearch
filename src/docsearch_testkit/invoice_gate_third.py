"""Gate invoice families, part three (M15-T35): the third replacement layout.

``gate_boxed``: the title, then the form, serial and number on one centred line and the date under
it; the seller and the buyer in two boxes side by side, each label above its value; the items in
a full grid of cells, and the totals as the last rows of the table; the words and the signature.
Measured once, at the gate only; rule code never reads this module (see ``invoice_gate``).
Content is never logged.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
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
from docsearch_testkit.invoice_gate_more import address_row
from docsearch_testkit.invoice_page import (
    BODY_PT,
    FieldPiece,
    PageBuilder,
    PageDraft,
    fitting_size,
)
from docsearch_testkit.invoice_parts import ROW_PT
from docsearch_testkit.invoice_real_blocks import amount_in_words, signature_block
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    Grid,
    centred,
    date_padded,
    date_piece,
    money_piece,
    total_money,
)
from docsearch_testkit.invoice_real_tables import item_table, total_rows

TITLE_PT: Final = 12.0
ID_LINE: Final = 104.0
DATE_LINE: Final = 120.0
BOX_TOP: Final = 140.0
BOX_HEIGHT: Final = 124.0
LEFT_BOX: Final = (LEFT, 290.0)
RIGHT_BOX: Final = (302.0, RIGHT)
BOX_INSET: Final = 10.0
TABLE_TOP: Final = 300.0
TOTALS_LABEL_X: Final = 96.0
BOXED_GRID: Final[Grid] = {
    "no": (LEFT + 4.0, False),
    "name": (LEFT + 40.0, False),
    "unit": (290.0, False),
    "qty": (350.0, True),
    "price": (420.0, True),
    "amount": (RIGHT, True),
}
BOXED_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa, dịch vụ",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Tiền",
}
Totals = Sequence[tuple[str, tuple[str, *tuple[FieldPiece, ...]]]]


def gate_boxed(rng: random.Random) -> tuple[PageDraft, ...]:
    """One page: the boxed parties, a full grid, the totals as table rows and the closing lines."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%",)))
    page = PageBuilder()
    centred(page, 84.0, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", size=TITLE_PT)
    _id_line(page, inv)
    day = date_piece(inv.issue_date)
    centred(page, DATE_LINE, f"Ngày {date_padded(inv.issue_date)}", day, size=SMALL_PT)
    _party_box(page, LEFT_BOX, "Tổ chức bán:", inv.seller, (SELLER_NAME, SELLER_TAX_CODE))
    _party_box(page, RIGHT_BOX, "Khách mua hàng:", inv.buyer, (BUYER_NAME, BUYER_TAX_CODE))
    end = item_table(page, TABLE_TOP, BOXED_GRID, [BOXED_HEAD], inv.lines, Style.DOT, rules="full")
    cursor = total_rows(page, end + ROW_PT, TOTALS_LABEL_X, RIGHT, _totals(inv))
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Số tiền viết bằng chữ:", capital=True, below=True
    )
    signature_block(page, inv, cursor + ROW_PT, signer="", valid=False)
    return (page.build(),)


def _id_line(page: PageBuilder, inv: EInvoice) -> None:
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    line = f"Mẫu số: {inv.form}   Ký hiệu: {inv.serial}   Số: {inv.number}"
    centred(page, ID_LINE, line, form, serial, number, size=SMALL_PT)


def _totals(inv: EInvoice) -> Totals:
    return (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT)),
        ("Thuế GTGT (10%)", money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.DOT)),
        ("Tổng thanh toán", total_money(inv.total, Style.DOT, "VND")),
    )


def _party_box(
    page: PageBuilder,
    span: tuple[float, float],
    caption: str,
    party: Party,
    fields: tuple[str, str],
) -> None:
    """A box with its caption inside; name, tax code and address, each label above its value."""
    left, right = span
    page.box(left, BOX_TOP, right, BOX_TOP + BOX_HEIGHT)
    x = left + BOX_INSET
    width = right - left - 2 * BOX_INSET
    page.text(x, BOX_TOP + 14.0, caption, size=SMALL_PT)
    name_field, tax_field = fields
    name = party.name
    name_piece = FieldPiece(name_field, name, name)
    _above(page, x, BOX_TOP + 30.0, "Tên đơn vị:", name, name_piece, width=width)
    code = party.tax_code or ""
    tax_piece = FieldPiece(tax_field, code, code)
    _above(page, x, BOX_TOP + 58.0, "Mã số thuế:", code, tax_piece, width=width)
    address = (x, BOX_TOP + 86.0, "Địa chỉ:")
    address_row(page, address, (x, BOX_TOP + 100.0), party.address or "", width)


def _above(
    page: PageBuilder,
    x: float,
    top: float,
    label: str,
    value: str,
    *fields: FieldPiece,
    width: float,
) -> None:
    """A label and, on the line under it, the value shrunk to fit the width."""
    page.text(x, top, label, size=SMALL_PT)
    size = fitting_size(value, width, BODY_PT)
    page.text(x, top + ROW_PT, value, *fields, size=size)
