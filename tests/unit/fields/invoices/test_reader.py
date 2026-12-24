"""The invoice reader as a whole: its claim, its order, its words and its limit (M15-T13)."""

from __future__ import annotations

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.fields.base import DocumentReaderRegistry, DocumentText
from docsearch.fields.invoices import InvoiceReader
from tests.unit.fields.invoices.page_builder import (
    SAMPLE_INVOICE,
    document_of,
    fields_of,
    word_source_of,
)

FIELD_ORDER = (
    "invoice_form",
    "invoice_serial",
    "invoice_number",
    "issue_date",
    "seller_name",
    "seller_tax_code",
    "buyer_name",
    "buyer_tax_code",
    "subtotal",
    "vat_total",
    "total",
    "currency",
    "amount_in_words",
)


def test_reader_is_an_invoice_reader_that_needs_words() -> None:
    reader = InvoiceReader()
    assert reader.doc_type is DocumentType.INVOICE
    assert reader.needs_words is True


def test_sample_is_claimed_and_read_in_a_fixed_order() -> None:
    doc = document_of(SAMPLE_INVOICE[0])
    reader = InvoiceReader()
    assert reader.recognise(doc) is True
    assert tuple(field.name for field in reader.read(doc)) == FIELD_ORDER


def test_every_field_has_its_page_raw_and_a_box() -> None:
    for field in InvoiceReader().read(document_of(SAMPLE_INVOICE[0])):
        assert field.page == 1, field.name
        assert field.raw, field.name
        assert 0.0 <= field.box.x0 <= field.box.x1 <= 1.0, field.name
        assert 0.0 <= field.box.y0 <= field.box.y1 <= 1.0, field.name


def test_passage_found_once_in_the_page_has_its_span() -> None:
    field = fields_of(document_of(SAMPLE_INVOICE[0]))["invoice_number"]
    assert field.span is not None
    assert field.span.end - field.span.start == len(field.raw)


def test_scan_name_is_sure_only_above_the_limit() -> None:
    doc = document_of(SAMPLE_INVOICE[0], source=RecordSource.SCAN, confidence=95.0)
    assert fields_of(doc)["invoice_number"].level.value == "sure"
    strict = {field.name: field for field in InvoiceReader(confidence_limit=101.0).read(doc)}
    assert strict["invoice_number"].level.value != "sure"


def test_registry_without_word_boxes_gives_the_type_and_no_fields() -> None:
    doc = document_of(SAMPLE_INVOICE[0])
    text_only = DocumentText(source=doc.source, pages=doc.pages)
    record = DocumentReaderRegistry((InvoiceReader(),)).read_document(text_only)
    assert record is not None
    assert record.doc_type is DocumentType.INVOICE
    assert record.fields == ()


def test_registry_with_a_word_source_reads_the_fields() -> None:
    doc = document_of(SAMPLE_INVOICE[0])
    text_only = DocumentText(source=doc.source, pages=doc.pages)
    source = word_source_of(doc)
    record = DocumentReaderRegistry((InvoiceReader(),)).read_document(text_only, source)
    assert record is not None
    assert tuple(item.read.name for item in record.fields) == FIELD_ORDER
