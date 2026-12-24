"""Look-alikes of the synthetic invoices (M15-T19): papers that are not invoices.

A receipt, a delivery note, a quotation and a payment request (which names an invoice number).
Each has ``doc_type`` None and no fields, so a rule that fires on the words "hóa đơn" alone is
measured as wrong. Their names, addresses and amounts come from the same fictional lists as the
invoices. Held-out and gate look-alikes are written in ``invoice_held_out`` and ``invoice_gate``.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.einvoice_build import ADDRESSES, BUYER_NAMES, PERSON_NAMES, SELLER_NAMES
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_content import (
    InvoiceFamily,
    Layout,
    Spec,
    Style,
    date_slash,
    draw_invoice,
    drawn,
)
from docsearch_testkit.invoice_page import PageBuilder, PageDraft, text_width
from docsearch_testkit.invoice_parts import DEFAULT_COLUMNS, ROW_PT, amount_text, item_rows
from docsearch_testkit.pdf_bytes import PAGE_RECT

TITLE_PT: Final = 13.0
FIRST_ROW: Final = 130.0
LEFT: Final = 56.0
ROW_COUNT: Final = 4


def _title(page: PageBuilder, text: str) -> None:
    x = (PAGE_RECT.width - text_width(text, TITLE_PT)) / 2
    page.text(x, 96.0, text, size=TITLE_PT)


def _lines(page: PageBuilder, top: float, texts: Sequence[str]) -> float:
    """One plain line per text; returns the baseline below the last one."""
    cursor = top
    for text in texts:
        page.text(LEFT, cursor, text)
        cursor += ROW_PT
    return cursor


def _items(rng: random.Random) -> EInvoice:
    return draw_invoice(rng, Spec(rows=ROW_COUNT))


def _receipt(rng: random.Random) -> tuple[PageDraft, ...]:
    page = PageBuilder()
    _title(page, "PHIẾU THU")
    amount = Decimal(rng.randrange(100_000, 9_000_000, 1_000))
    texts = (
        f"Ngày {date_slash(_items(rng).issue_date)}",
        f"Người nộp tiền: {rng.choice(PERSON_NAMES)}",
        f"Địa chỉ: {rng.choice(ADDRESSES)}",
        f"Lý do nộp: thanh toán tiền hàng cho {rng.choice(BUYER_NAMES)}",
        f"Số tiền: {amount_text(amount, Style.DOT, 'đ')}",
    )
    bottom = _lines(page, FIRST_ROW, texts)
    _lines(page, bottom + ROW_PT, ("Người nộp tiền", "Thủ quỹ"))
    return (page.build(),)


def _delivery(rng: random.Random) -> tuple[PageDraft, ...]:
    page = PageBuilder()
    inv = _items(rng)
    _title(page, "PHIẾU GIAO HÀNG")
    bottom = _lines(
        page,
        FIRST_ROW,
        (
            f"Đơn vị giao: {rng.choice(SELLER_NAMES)}",
            f"Đơn vị nhận: {rng.choice(BUYER_NAMES)}",
            f"Địa điểm giao: {rng.choice(ADDRESSES)}",
        ),
    )
    table = item_rows(page, bottom + ROW_PT, inv.lines, Style.DOT, DEFAULT_COLUMNS)
    _lines(page, table + ROW_PT, ("Người giao hàng ký tên", "Người nhận hàng ký tên"))
    return (page.build(),)


def _quotation(rng: random.Random) -> tuple[PageDraft, ...]:
    page = PageBuilder()
    inv = _items(rng)
    _title(page, "BÁO GIÁ")
    bottom = _lines(
        page,
        FIRST_ROW,
        (
            f"Kính gửi: {rng.choice(BUYER_NAMES)}",
            f"Ngày báo giá: {date_slash(inv.issue_date)}",
            "Báo giá có hiệu lực trong ba mươi ngày kể từ ngày báo giá.",
        ),
    )
    table = item_rows(page, bottom + ROW_PT, inv.lines, Style.DOT, DEFAULT_COLUMNS)
    total = amount_text(drawn(inv.subtotal, "subtotal"), Style.DOT, "đ")
    _lines(page, table + ROW_PT, (f"Cộng (chưa thuế): {total}", "Thời gian giao: bảy ngày"))
    return (page.build(),)


def _request(rng: random.Random) -> tuple[PageDraft, ...]:
    page = PageBuilder()
    inv = _items(rng)
    _title(page, "GIẤY ĐỀ NGHỊ THANH TOÁN")
    texts = (
        f"Người đề nghị: {rng.choice(PERSON_NAMES)}",
        f"Căn cứ hóa đơn số {inv.number} ngày {date_slash(inv.issue_date)}",
        f"của {inv.seller.name}.",
        f"Số tiền đề nghị thanh toán: {amount_text(inv.total, Style.DOT, 'đ')}",
        "Đề nghị kế toán thanh toán trong kỳ gần nhất.",
    )
    bottom = _lines(page, FIRST_ROW, texts)
    _lines(page, bottom + ROW_PT, ("Giám đốc phê duyệt",))
    return (page.build(),)


def _look(name: str, split: Split, layout: Layout) -> InvoiceFamily:
    return InvoiceFamily(
        name=name,
        split=split,
        doc_type=None,
        tags=frozenset({"look_alike"}),
        layout=layout,
    )


TUNING_INVOICE_LOOK_ALIKES: Final[tuple[InvoiceFamily, ...]] = (
    _look("look_receipt", Split.TUNING, _receipt),
    _look("look_delivery", Split.TUNING, _delivery),
    _look("look_quotation", Split.TUNING, _quotation),
    _look("look_request", Split.TUNING, _request),
)
