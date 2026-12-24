"""Invoice families of the first held-out set (M15-T19), moved to tuning in M15-T31.

Two invoice layouts and one look-alike: a letterhead with the numbers on the right, and values
written before their labels. The other layouts are in ``invoice_layouts_fourth``. The set is
used up (its errors were read), so its families are tuning families now: they keep their bytes,
their names and their place in ``ALL_INVOICE_FAMILIES``. The reader has not learned them yet
(``NOT_LEARNED_YET`` in ``invoice_gen``).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import DocumentType
from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    BUYER_NAME,
    BUYER_TAX_CODE,
    CURRENCY,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
    Split,
)
from docsearch_testkit.invoice_content import (
    InvoiceFamily,
    Layout,
    Spec,
    Style,
    date_dashes,
    date_short_words,
    draw_invoice,
    drawn,
    money,
    spaced_code,
    without_zeros,
)
from docsearch_testkit.invoice_layouts_fourth import grid_two_pages, ledger_column
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, Columns, item_rows, right_text, table_header
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

RIGHT: Final = PAGE_RECT.width - MARGIN
MIDDLE: Final = 300.0
SMALL_PT: Final = 8.5
CELL_PT: Final = 9.0
COLUMNS: Final = Columns(no=56, name=76, unit=300, qty=350, price=410, amount=480)
HEAD: Final = ("STT", "Hàng hóa", "ĐVT", "SL", "Giá", "Tiền")


def _amount(value: Decimal, style: Style, suffix: str) -> str:
    text = money(value, style)
    return f"{text} {suffix}" if suffix else text


def _tax_text(code: str | None, spaced: bool) -> str:
    if code is None:
        return "không có"
    return spaced_code(code) if spaced else code


def _amounts(inv: EInvoice, style: Style, suffix: str) -> tuple[tuple[str, str, Decimal], ...]:
    """(name, text, value) of the three totals, in the layout's style."""
    return (
        (
            SUBTOTAL,
            _amount(drawn(inv.subtotal, "subtotal"), style, suffix),
            drawn(inv.subtotal, "subtotal"),
        ),
        (
            VAT_TOTAL,
            _amount(drawn(inv.vat_total, "VAT total"), style, suffix),
            drawn(inv.vat_total, "VAT total"),
        ),
        (TOTAL, _amount(inv.total, style, suffix), inv.total),
    )


def _words_upper(inv: EInvoice) -> str:
    return drawn(inv.total_in_words, "words").upper()


def letterhead(rng: random.Random) -> tuple[PageDraft, ...]:
    """Seller as a letterhead (name large, no label); the numbers stand on the right."""
    inv = draw_invoice(rng, Spec(rows=7, rates=("10%", "8%")))
    page = PageBuilder()
    page.text(MARGIN, 86, "HÓA ĐƠN BÁN HÀNG", size=13)
    seller = inv.seller
    seller_name = FieldPiece(SELLER_NAME, seller.name, seller.name)
    page.text(MARGIN, 108, seller.name, seller_name, size=12)
    page.text(MARGIN, 124, f"Trụ sở: {seller.address}", size=SMALL_PT)
    tax = _tax_text(seller.tax_code, spaced=True)
    page.text(MARGIN, 140, f"MST: {tax}", FieldPiece(SELLER_TAX_CODE, seller.tax_code or "", tax))
    number = without_zeros(inv.number)
    serial = f"Ký hiệu HĐ: {inv.serial}"
    right_text(page, RIGHT, 106, f"Số HĐ: {number}", FieldPiece(INVOICE_NUMBER, number, number))
    right_text(page, RIGHT, 122, serial, FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial))
    right_text(page, RIGHT, 138, f"Mẫu: {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    page.rule(MARGIN, 152, RIGHT)
    page.text(MARGIN, 170, "Khách hàng", size=BODY_PT)
    buyer = inv.buyer
    page.text(
        MARGIN, 186, f"Người mua: {buyer.name}", FieldPiece(BUYER_NAME, buyer.name, buyer.name)
    )
    buyer_tax = buyer.tax_code or ""
    page.text(
        MARGIN, 202, f"MST người mua: {buyer_tax}", FieldPiece(BUYER_TAX_CODE, buyer_tax, buyer_tax)
    )
    day = date_short_words(inv.issue_date)
    page.text(MARGIN, 222, f"Ngày lập: {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    below = item_rows(page, table_header(page, 242, COLUMNS, HEAD), inv.lines, Style.SPACE, COLUMNS)
    return _letterhead_totals(page, inv, below)


def _letterhead_totals(page: PageBuilder, inv: EInvoice, top: float) -> tuple[PageDraft, ...]:
    labels = ("Thành tiền trước thuế", "Thuế GTGT", "Phải thanh toán")
    cursor = top + ROW_PT
    for label, (name, text, value) in zip(labels, _amounts(inv, Style.SPACE, ""), strict=True):
        page.text(MIDDLE, cursor, label)
        right_text(page, RIGHT, cursor, text, FieldPiece(name, value, text))
        cursor += ROW_PT
    words = drawn(inv.total_in_words, "words")
    page.text(MARGIN, cursor + ROW_PT, "Tổng số tiền bằng chữ:")
    page.text(MARGIN, cursor + 2 * ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words))
    currency = FieldPiece(CURRENCY, inv.currency, inv.currency)
    page.text(MARGIN, cursor + 4 * ROW_PT, f"Tiền tệ: {inv.currency}", currency)
    return (page.build(),)


def value_first(rng: random.Random) -> tuple[PageDraft, ...]:
    """Each value is written before its label, after a bar: ``value | label``."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%",)))
    page = PageBuilder()
    title = "HÓA ĐƠN"
    page.text(MARGIN, 86, title, size=12)
    number = inv.number
    page.text(MARGIN, 108, f"{inv.form} | mẫu số", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    page.text(
        200, 108, f"{inv.serial} | ký hiệu", FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    )
    page.text(340, 108, f"{number} | số", FieldPiece(INVOICE_NUMBER, number, number))
    cursor = _value_first_parties(page, inv, 140)
    day = date_dashes(inv.issue_date)
    page.text(
        MARGIN, cursor + ROW_PT, f"{day} | ngày lập", FieldPiece(ISSUE_DATE, inv.issue_date, day)
    )
    below = item_rows(
        page, table_header(page, cursor + 3 * ROW_PT, COLUMNS, HEAD), inv.lines, Style.DOT, COLUMNS
    )
    return _value_first_totals(page, inv, below + ROW_PT)


def _value_first_parties(page: PageBuilder, inv: EInvoice, top: float) -> float:
    columns = ((MARGIN, inv.seller, "bên bán"), (MIDDLE, inv.buyer, "bên mua"))
    for x, party, role in columns:
        page.text(x, top, role.upper(), size=SMALL_PT)
        page.text(
            x,
            top + ROW_PT,
            f"{party.name} | tên",
            FieldPiece(_name_field(role), party.name, party.name),
            size=CELL_PT,
        )
        tax = spaced_code(party.tax_code or "")
        page.text(
            x,
            top + 2 * ROW_PT,
            f"{tax} | mã số thuế",
            FieldPiece(_tax_field(role), party.tax_code or "", tax),
            size=CELL_PT,
        )
    return top + 3 * ROW_PT


def _name_field(role: str) -> str:
    return SELLER_NAME if role == "bên bán" else BUYER_NAME


def _tax_field(role: str) -> str:
    return SELLER_TAX_CODE if role == "bên bán" else BUYER_TAX_CODE


def _value_first_totals(page: PageBuilder, inv: EInvoice, top: float) -> tuple[PageDraft, ...]:
    cursor = top
    for label, (name, text, value) in zip(
        ("tiền hàng", "thuế", "tổng"), _amounts(inv, Style.DOT, "đồng"), strict=True
    ):
        right_text(page, RIGHT, cursor, f"{text}  {label}", FieldPiece(name, value, text))
        cursor += ROW_PT
    words = _words_upper(inv)
    page.text(MARGIN, cursor + ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words))
    return (page.build(),)


def reconciliation(rng: random.Random) -> tuple[PageDraft, ...]:
    """A look-alike: minutes that list invoice numbers and sums; no field in it."""
    page = PageBuilder()
    page.text(MARGIN, 96, "BIÊN BẢN ĐỐI CHIẾU CHỨNG TỪ", size=12)
    rows = []
    for _ in range(4):
        number = f"{rng.randrange(1, 10**8):08d}"
        amount = money(Decimal(rng.randrange(100_000, 9_000_000, 1_000)), Style.DOT)
        rows.append(f"Chứng từ số {number}: {amount} đồng, đã đối chiếu với sổ cái.")
    cursor = 130.0
    for row in rows:
        page.text(MARGIN, cursor, row)
        cursor += ROW_PT
    page.text(MARGIN, cursor + ROW_PT, "Hai bên xác nhận nội dung trên là đúng.")
    return (page.build(),)


def _family(
    name: str, split: Split, layout: Layout, doc_type: DocumentType | None
) -> InvoiceFamily:
    return InvoiceFamily(name=name, split=split, doc_type=doc_type, tags=frozenset(), layout=layout)


MOVED_INVOICES: Final[tuple[InvoiceFamily, ...]] = (
    _family("ho_letterhead", Split.TUNING, letterhead, DocumentType.INVOICE),
    _family("ho_value_first", Split.TUNING, value_first, DocumentType.INVOICE),
    _family("ho_grid_two_pages", Split.TUNING, grid_two_pages, DocumentType.INVOICE),
    _family("ho_ledger_column", Split.TUNING, ledger_column, DocumentType.INVOICE),
    _family("ho_reconciliation", Split.TUNING, reconciliation, None),
)
