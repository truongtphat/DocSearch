"""Registry of document readers: claims, refusals, validation and the record it returns."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from docsearch.domain.document_fields import (
    DocumentType,
    FieldLevel,
    ReadField,
    RecordSource,
    TextSpan,
)
from docsearch.fields.base import (
    RULES_VERSION,
    DocumentReaderRegistry,
    DocumentText,
    FieldReaderError,
    PageText,
)


@dataclass(frozen=True)
class FakeReader:
    """A reader for tests: claims every document whose text holds ``keyword``."""

    doc_type: DocumentType
    keyword: str
    fields: tuple[ReadField, ...] = ()

    def recognise(self, doc: DocumentText) -> bool:
        return any(self.keyword in page.text for page in doc.pages)

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        del doc
        return self.fields


def _text(*pages: str, source: RecordSource = RecordSource.TEXT) -> DocumentText:
    return DocumentText(
        source=source,
        pages=tuple(PageText(number=i, text=text) for i, text in enumerate(pages, start=1)),
    )


def _field(name: str = "party_name") -> ReadField:
    return ReadField(
        name=name,
        raw="Ví Dụ",
        value="Ví Dụ",
        page=1,
        level=FieldLevel.SURE,
        span=TextSpan(0, 5),
    )


def test_no_reader_claiming_gives_no_record() -> None:
    registry = DocumentReaderRegistry([FakeReader(DocumentType.CONTRACT, "ALPHA")])
    assert registry.read_document(_text("nothing to see")) is None


def test_one_claim_gives_a_record_with_source_version_and_fields() -> None:
    field = _field()
    registry = DocumentReaderRegistry([FakeReader(DocumentType.CONTRACT, "ALPHA", (field,))])
    record = registry.read_document(_text("ALPHA text", source=RecordSource.WORD))
    assert record is not None
    assert record.doc_type is DocumentType.CONTRACT
    assert record.source is RecordSource.WORD
    assert record.rules_version == RULES_VERSION
    assert [item.read for item in record.fields] == [field]


def test_a_claim_without_fields_still_gives_a_record() -> None:
    registry = DocumentReaderRegistry([FakeReader(DocumentType.INVOICE, "BETA")])
    record = registry.read_document(_text("BETA"))
    assert record is not None
    assert record.doc_type is DocumentType.INVOICE
    assert record.fields == ()


def test_two_claims_give_no_record() -> None:
    registry = DocumentReaderRegistry(
        [
            FakeReader(DocumentType.CONTRACT, "GAMMA", (_field(),)),
            FakeReader(DocumentType.INVOICE, "GAMMA", (_field("total"),)),
        ]
    )
    assert registry.read_document(_text("GAMMA")) is None


def test_a_reader_registered_later_is_used_without_editing_core_code() -> None:
    registry = DocumentReaderRegistry()
    registry.register(FakeReader(DocumentType.CONTRACT, "DELTA"))
    assert registry.doc_types() == (DocumentType.CONTRACT,)
    record = registry.read_document(_text("DELTA"))
    assert record is not None and record.fields == ()


def test_doc_types_follow_registration_order() -> None:
    registry = DocumentReaderRegistry(
        [FakeReader(DocumentType.INVOICE, "X"), FakeReader(DocumentType.CONTRACT, "Y")]
    )
    assert registry.doc_types() == (DocumentType.INVOICE, DocumentType.CONTRACT)


def test_duplicate_document_type_is_refused() -> None:
    registry = DocumentReaderRegistry([FakeReader(DocumentType.CONTRACT, "X")])
    with pytest.raises(FieldReaderError):
        registry.register(FakeReader(DocumentType.CONTRACT, "Y"))


def test_invalid_readers_are_refused() -> None:
    with pytest.raises(FieldReaderError):
        DocumentReaderRegistry([FakeReader("contract", "X")])  # type: ignore[arg-type]  # a string is no DocumentType

    @dataclass(frozen=True)
    class NoRead:
        doc_type: DocumentType = DocumentType.CONTRACT

        def recognise(self, doc: DocumentText) -> bool:
            return bool(doc.pages)

    with pytest.raises(FieldReaderError):
        DocumentReaderRegistry([NoRead()])  # type: ignore[list-item]  # the class has no read method


def test_page_text_refuses_a_page_below_one_and_a_bool_number() -> None:
    with pytest.raises(ValueError):
        PageText(number=0, text="")
    with pytest.raises(ValueError):
        PageText(number=True, text="")


def test_document_text_refuses_duplicate_or_unordered_pages() -> None:
    first, second = PageText(1, "a"), PageText(2, "b")
    with pytest.raises(ValueError):
        DocumentText(source=RecordSource.TEXT, pages=(first, first))
    with pytest.raises(ValueError):
        DocumentText(source=RecordSource.TEXT, pages=(second, first))


def test_document_text_allows_empty_pages_and_no_pages() -> None:
    empty = DocumentText(source=RecordSource.SCAN, pages=(PageText(1, ""),))
    assert empty.pages[0].text == ""
    assert DocumentText(source=RecordSource.TEXT, pages=()).pages == ()
