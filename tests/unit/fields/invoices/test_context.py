"""The laid-out pages and the reading of one field from its readings (M15-T13, step 3-4)."""

from __future__ import annotations

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import Reading, build_context
from docsearch.fields.invoices.judging import CONFIDENT_REASON, LOW_CONFIDENCE, read_field
from docsearch.fields.layout import split_cells
from tests.unit.fields.invoices.page_builder import (
    SAMPLE_INVOICE,
    document_of,
    fields_of,
)


def test_pages_without_word_boxes_are_not_laid_out() -> None:
    boxed = document_of(SAMPLE_INVOICE[0])
    text_only = DocumentText(
        source=RecordSource.TEXT,
        pages=(boxed.pages[0], PageText(number=2, text="Trang hai")),
        words=boxed.words,
    )
    ctx = build_context(text_only)
    assert [page.number for page in ctx.pages] == [1]


def test_label_inside_a_cell_is_no_label() -> None:
    rows = [[("Địa chỉ: Số 88 Đường Mẫu", 50)], [("Số hóa đơn: 00000032", 300)]]
    page = build_context(document_of(rows)).first()
    assert page is not None
    numbers = page.occurrences(lab.NUMBER_LABELS)
    assert [item.cell.text for item in numbers] == ["Số hóa đơn: 00000032"]


def test_two_candidates_give_check_with_competing_values() -> None:
    page = build_context(document_of(SAMPLE_INVOICE[0])).first()
    assert page is not None
    words = split_cells(page.lines[0])[0].words
    first = Reading(name="invoice_number", value="1", raw="1", page=page, words=words[:1])
    second = Reading(name="invoice_number", value="2", raw="2", page=page, words=words[:1])
    field = read_field("invoice_number", [first, second], RecordSource.TEXT, 70.0)
    assert field is not None
    assert field.level.value == "check"
    assert "competing_values" in field.reasons


def test_no_readings_give_no_field() -> None:
    assert read_field("invoice_number", [], RecordSource.TEXT, 70.0) is None


def test_scan_word_below_the_limit_is_never_sure() -> None:
    doc = document_of(SAMPLE_INVOICE[0], source=RecordSource.SCAN, confidence=40.0)
    field = fields_of(doc)["invoice_number"]
    assert field.level.value == "check"
    assert LOW_CONFIDENCE in field.reasons


def test_scan_name_with_confident_words_is_sure() -> None:
    doc = document_of(SAMPLE_INVOICE[0], source=RecordSource.SCAN, confidence=95.0)
    field = fields_of(doc)["invoice_number"]
    assert field.level.value == "sure"
    assert CONFIDENT_REASON in field.reasons


def test_scan_amount_with_nothing_to_confirm_is_not_sure() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Tổng cộng thanh toán: 110.000 đồng", 300)]]
    doc = document_of(rows, source=RecordSource.SCAN, confidence=99.0)
    field = fields_of(doc)["total"]
    assert field.level.value != "sure"
    assert CONFIDENT_REASON not in field.reasons
