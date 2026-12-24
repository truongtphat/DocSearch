"""Tests of the invoice page builder (M15-T19): refusals, deterministic PDF bytes, text layer."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import FieldValue
from docsearch_testkit.field_truth import PARTY_NAME, TOTAL
from docsearch_testkit.invoice_page import (
    FieldPiece,
    PageBuilder,
    fitting_size,
    pages_pdf,
    text_width,
)
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT


def _piece(raw: str, name: str = PARTY_NAME, value: FieldValue | None = None) -> FieldPiece:
    return FieldPiece(name, raw if value is None else value, raw)


def test_page_with_fields_draws_the_text_layer(tmp_path: Path) -> None:
    page = PageBuilder()
    page.text(MARGIN, 100, "Đơn vị bán hàng: Công ty Mẫu Thử", _piece("Công ty Mẫu Thử"))
    page.rule(MARGIN, 120, PAGE_RECT.width - MARGIN)
    page.box(MARGIN, 130, MARGIN + 200, 160)
    pdf = tmp_path / "page.pdf"
    pdf.write_bytes(pages_pdf([page.build()]))
    doc = pymupdf.open(str(pdf))
    try:
        assert doc.page_count == 1
        assert "Công ty Mẫu Thử" in doc[0].get_text()
    finally:
        doc.close()


def test_same_page_gives_the_same_bytes() -> None:
    page = PageBuilder()
    total = FieldPiece(TOTAL, Decimal("1100000"), "1.100.000 đ")
    page.text(MARGIN, 100, "Tổng cộng 1.100.000 đ", total)
    built = page.build()
    assert pages_pdf([built]) == pages_pdf([built])


def test_a_field_passage_must_be_in_its_text() -> None:
    page = PageBuilder()
    with pytest.raises(ValueError, match="is not in its text"):
        page.text(MARGIN, 100, "Công ty Mẫu Thử", _piece("Công ty khác"))


def test_a_text_outside_the_margins_is_refused() -> None:
    page = PageBuilder()
    with pytest.raises(ValueError, match="outside the page margins"):
        page.text(MARGIN - 20, 100, "Lệch trái")
    with pytest.raises(ValueError, match="outside the page margins"):
        page.text(PAGE_RECT.width - MARGIN - 5, 100, "Một dòng chữ đủ dài để tràn ra ngoài lề")
    with pytest.raises(ValueError, match="outside the page margins"):
        page.text(MARGIN, PAGE_RECT.height - MARGIN + 30, "Dưới đáy trang")


def test_two_overlapping_texts_are_refused() -> None:
    page = PageBuilder()
    page.text(MARGIN, 100, "Dòng thứ nhất")
    with pytest.raises(ValueError, match="overlap"):
        page.text(MARGIN + 10, 102, "Dòng chồng lên")


def test_texts_side_by_side_and_on_separate_lines_are_accepted() -> None:
    page = PageBuilder()
    page.text(MARGIN, 100, "Bên trái")
    page.text(MARGIN + text_width("Bên trái", 10) + 2, 100, "Bên phải")
    page.text(MARGIN, 120, "Dòng dưới")
    assert len(page.build().texts) == 3


def test_a_rule_or_box_outside_the_margins_or_reversed_is_refused() -> None:
    page = PageBuilder()
    with pytest.raises(ValueError, match="outside the page margins"):
        page.box(MARGIN - 10, 100, 200, 140)
    with pytest.raises(ValueError, match="first corner"):
        page.box(300, 140, 200, 100)
    with pytest.raises(ValueError, match="outside the page margins"):
        page.rule(MARGIN, 100, PAGE_RECT.width)


def test_blank_text_and_empty_page_are_refused() -> None:
    page = PageBuilder()
    with pytest.raises(ValueError, match="blank"):
        page.text(MARGIN, 100, "   ")
    with pytest.raises(ValueError, match="at least one text"):
        PageBuilder().build()


def test_fitting_size_shrinks_a_long_line_to_its_width() -> None:
    long_line = "Số tiền bằng chữ " * 4
    size = fitting_size(long_line, 300.0, 10.0)
    assert size < 10.0
    assert text_width(long_line, size) <= 300.0
    assert fitting_size("ngắn", 300.0, 10.0) == 10.0
