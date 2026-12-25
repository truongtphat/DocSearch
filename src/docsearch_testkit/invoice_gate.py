"""Gate invoice families (M15-T19, replacements in M15-T35): measured once, at the gate only.

Four invoices and one look-alike. The strip of parties (labels in capitals above the names) is
kept; the three other invoices are the replacements of M15-T35, written in ``invoice_gate_more``
and ``invoice_gate_third``, and they take the places of the families they replace. The look-alike
is a warehouse slip. Rule code and accuracy tests never read this module (guard test
``test_held_out_guard``).
"""

from __future__ import annotations

import random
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
    draw_invoice,
    drawn,
    money,
    without_zeros,
)
from docsearch_testkit.invoice_gate_more import gate_paged, gate_stacked
from docsearch_testkit.invoice_gate_third import gate_boxed
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, Columns, item_rows, right_text, table_header
from docsearch_testkit.pdf_bytes import MARGIN

SMALL_PT: Final = 8.5
BODY: Final = 9.0
COLUMNS: Final = Columns(no=56, name=76, unit=300, qty=350, price=410, amount=480)
HEAD: Final = ("No.", "Mặt hàng", "Đvt", "Số lượng", "Đơn giá", "Thành tiền")
SECOND_COLUMN: Final = 300.0


def _id_strip(page: PageBuilder, inv: EInvoice, top: float) -> None:
    number = without_zeros(inv.number)
    page.text(MARGIN, top, f"Mẫu số {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    page.text(200, top, f"Ký hiệu {inv.serial}", FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial))
    page.text(340, top, f"Số {number}", FieldPiece(INVOICE_NUMBER, number, number))


def strip_parties(rng: random.Random) -> tuple[PageDraft, ...]:
    """Parties as a strip: labels in capitals above, names, then tax codes and addresses."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%", "5%")))
    page = PageBuilder()
    page.text(MARGIN, 84, "HÓA ĐƠN GTGT", size=12)
    _id_strip(page, inv, 104)
    page.text(MARGIN, 128, "BÊN BÁN", size=SMALL_PT)
    page.text(SECOND_COLUMN, 128, "BÊN MUA", size=SMALL_PT)
    seller, buyer = inv.seller, inv.buyer
    page.text(
        MARGIN, 142, seller.name, FieldPiece(SELLER_NAME, seller.name, seller.name), size=BODY
    )
    page.text(
        SECOND_COLUMN, 142, buyer.name, FieldPiece(BUYER_NAME, buyer.name, buyer.name), size=BODY
    )
    seller_tax, buyer_tax = seller.tax_code or "", buyer.tax_code or ""
    page.text(MARGIN, 156, f"MST {seller_tax}", FieldPiece(SELLER_TAX_CODE, seller_tax, seller_tax))
    page.text(
        SECOND_COLUMN, 156, f"MST {buyer_tax}", FieldPiece(BUYER_TAX_CODE, buyer_tax, buyer_tax)
    )
    page.text(MARGIN, 170, seller.address or "", size=SMALL_PT)
    page.text(SECOND_COLUMN, 170, buyer.address or "", size=SMALL_PT)
    day = date_dashes(inv.issue_date)
    page.text(MARGIN, 192, f"Lập ngày {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    below = item_rows(page, table_header(page, 214, COLUMNS, HEAD), inv.lines, Style.SPACE, COLUMNS)
    return _strip_totals(page, inv, below + ROW_PT)


def _strip_totals(page: PageBuilder, inv: EInvoice, top: float) -> tuple[PageDraft, ...]:
    cursor = top
    for label, name, value in (
        ("Tiền hàng", SUBTOTAL, drawn(inv.subtotal, "subtotal")),
        ("Tiền thuế", VAT_TOTAL, drawn(inv.vat_total, "VAT total")),
        ("Thanh toán", TOTAL, inv.total),
    ):
        text = money(value, Style.SPACE)
        page.text(MARGIN, cursor, label, size=BODY)
        right_text(page, 250.0, cursor, text, FieldPiece(name, value, text), size=BODY)
        cursor += ROW_PT
    words = drawn(inv.total_in_words, "words")
    page.text(MARGIN, cursor + ROW_PT, "Số tiền bằng chữ", size=SMALL_PT)
    page.text(
        MARGIN, cursor + 2 * ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words), size=BODY
    )
    currency = FieldPiece(CURRENCY, inv.currency, inv.currency)
    page.text(MARGIN, cursor + 4 * ROW_PT, f"Tiền tệ {inv.currency}", currency, size=BODY)
    return (page.build(),)


def stock_slip(rng: random.Random) -> tuple[PageDraft, ...]:
    """A look-alike: a warehouse issue slip that refers to an invoice; no field in it."""
    inv = draw_invoice(rng, Spec(rows=3))
    page = PageBuilder()
    page.text(MARGIN, 96, "PHIẾU XUẤT KHO", size=12)
    page.text(MARGIN, 124, f"Kho xuất: {inv.seller.name}", size=BODY)
    page.text(MARGIN, 140, f"Lý do xuất: giao theo chứng từ số {inv.number}", size=BODY)
    below = item_rows(page, table_header(page, 170, COLUMNS, HEAD), inv.lines, Style.DOT, COLUMNS)
    page.text(MARGIN, below + ROW_PT, "Thủ kho ký tên")
    return (page.build(),)


def _family(
    name: str, split: Split, layout: Layout, doc_type: DocumentType | None
) -> InvoiceFamily:
    return InvoiceFamily(name=name, split=split, doc_type=doc_type, tags=frozenset(), layout=layout)


GATE_INVOICES: Final[tuple[InvoiceFamily, ...]] = (
    _family("gt_strip_parties", Split.GATE, strip_parties, DocumentType.INVOICE),
    _family("gt_fresh_paged", Split.GATE, gate_paged, DocumentType.INVOICE),
    _family("gt_fresh_stacked", Split.GATE, gate_stacked, DocumentType.INVOICE),
    _family("gt_fresh_boxed", Split.GATE, gate_boxed, DocumentType.INVOICE),
    _family("gt_stock_slip", Split.GATE, stock_slip, None),
)
