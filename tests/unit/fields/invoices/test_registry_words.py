"""Word boxes for a reader that needs them: the source, its pages, and the refusals (M15-T13)."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from docsearch.domain.document_fields import DocumentType, ReadField, RecordSource
from docsearch.domain.preview import WordBox
from docsearch.fields.base import (
    DocumentReaderRegistry,
    DocumentText,
    FieldReaderError,
    PageText,
    PageWords,
    reader_pages,
)


@dataclass
class SpyReader:
    """A reader for tests that counts its reads and remembers the words it was given."""

    doc_type: DocumentType
    keyword: str
    wants_words: bool | None = None
    reads: list[DocumentText] = field(default_factory=list)

    def recognise(self, doc: DocumentText) -> bool:
        return any(self.keyword in page.text for page in doc.pages)

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        self.reads.append(doc)
        return ()


@dataclass
class WordsSpyReader(SpyReader):
    """A reader that says it needs word boxes."""

    needs_words = True


@dataclass
class FalseWordsSpyReader(SpyReader):
    """A reader that says it does not need word boxes."""

    needs_words = False


def _pages(count: int, keyword: str = "hóa đơn") -> tuple[PageText, ...]:
    return tuple(PageText(number=n, text=keyword) for n in range(1, count + 1))


def _doc(count: int, keyword: str = "hóa đơn") -> DocumentText:
    return DocumentText(source=RecordSource.TEXT, pages=_pages(count, keyword))


def _page_words(number: int) -> PageWords:
    box = WordBox(text="hóa", x0=10.0, y0=10.0, x1=40.0, y1=20.0)
    return PageWords(number=number, words=(box,), width_pt=595.0, height_pt=842.0)


class CountingSource:
    """A word source for tests: records each call and gives one page of words per number."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, ...]] = []

    def __call__(self, numbers: tuple[int, ...]) -> tuple[PageWords, ...]:
        self.calls.append(numbers)
        return tuple(_page_words(number) for number in numbers)


def test_reader_pages_take_the_first_two_and_the_last() -> None:
    assert reader_pages(_doc(1)) == (1,)
    assert reader_pages(_doc(2)) == (1, 2)
    assert reader_pages(_doc(3)) == (1, 2, 3)
    assert reader_pages(_doc(7)) == (1, 2, 7)


def test_source_is_called_once_for_the_claiming_invoice_reader() -> None:
    reader = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")
    source = CountingSource()
    registry = DocumentReaderRegistry((reader,))
    registry.read_document(_doc(5), source)
    assert source.calls == [(1, 2, 5)]
    assert len(reader.reads) == 1
    assert [item.number for item in reader.reads[0].words] == [1, 2, 5]


def test_words_reach_the_reader_as_document_text() -> None:
    reader = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")
    registry = DocumentReaderRegistry((reader,))
    registry.read_document(_doc(2), CountingSource())
    assert reader.reads[0].words == (_page_words(1), _page_words(2))


def test_reader_that_needs_words_gives_a_record_with_no_fields_without_a_source() -> None:
    reader = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")
    record = DocumentReaderRegistry((reader,)).read_document(_doc(2))
    assert record is not None
    assert record.doc_type is DocumentType.INVOICE
    assert record.fields == ()
    assert reader.reads == []


def test_source_is_not_called_for_a_reader_without_the_attribute() -> None:
    reader = SpyReader(DocumentType.CONTRACT, "hóa đơn")
    source = CountingSource()
    record = DocumentReaderRegistry((reader,)).read_document(_doc(3), source)
    assert record is not None
    assert source.calls == []
    assert reader.reads[0].words == ()


def test_attribute_false_counts_as_no_words() -> None:
    reader = FalseWordsSpyReader(DocumentType.CONTRACT, "hóa đơn")
    source = CountingSource()
    DocumentReaderRegistry((reader,)).read_document(_doc(1), source)
    assert source.calls == []


def test_source_is_not_called_when_no_reader_claims() -> None:
    reader = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")
    source = CountingSource()
    assert DocumentReaderRegistry((reader,)).read_document(_doc(2, "contract"), source) is None
    assert source.calls == []
    assert reader.reads == []


def test_source_is_not_called_when_two_readers_claim() -> None:
    first = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")
    second = WordsSpyReader(DocumentType.CONTRACT, "hóa đơn")
    source = CountingSource()
    registry = DocumentReaderRegistry((first, second))
    assert registry.read_document(_doc(2), source) is None
    assert source.calls == []
    assert first.reads == [] and second.reads == []


def test_a_source_that_gives_pages_not_in_the_document_is_refused() -> None:
    reader = WordsSpyReader(DocumentType.INVOICE, "hóa đơn")

    def wrong_source(numbers: tuple[int, ...]) -> tuple[PageWords, ...]:
        del numbers
        return (_page_words(9),)

    with pytest.raises(FieldReaderError):
        DocumentReaderRegistry((reader,)).read_document(_doc(2), wrong_source)


def test_document_words_must_be_unique_in_order_and_pages_of_the_document() -> None:
    pages = _pages(3)
    ok = DocumentText(source=RecordSource.TEXT, pages=pages, words=(_page_words(2),))
    assert [item.number for item in ok.words] == [2]
    with pytest.raises(ValueError):
        DocumentText(source=RecordSource.TEXT, pages=pages, words=(_page_words(9),))
    with pytest.raises(ValueError):
        DocumentText(source=RecordSource.TEXT, pages=pages, words=(_page_words(2), _page_words(2)))
    with pytest.raises(ValueError):
        DocumentText(source=RecordSource.TEXT, pages=pages, words=(_page_words(3), _page_words(1)))


def test_page_words_refuse_a_bad_page_number_or_size() -> None:
    box = WordBox(text="a", x0=0.0, y0=0.0, x1=1.0, y1=1.0)
    with pytest.raises(ValueError):
        PageWords(number=0, words=(box,), width_pt=1.0, height_pt=1.0)
    with pytest.raises(ValueError):
        PageWords(number=1, words=(box,), width_pt=0.0, height_pt=1.0)
    with pytest.raises(ValueError):
        PageWords(number=1, words=(box,), width_pt=1.0, height_pt=float("nan"))


def test_existing_calls_without_words_still_work() -> None:
    reader = SpyReader(DocumentType.CONTRACT, "hóa đơn")
    record = DocumentReaderRegistry((reader,)).read_document(_doc(1))
    assert record is not None
    assert record.source is RecordSource.TEXT
