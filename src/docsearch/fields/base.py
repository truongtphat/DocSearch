"""Document reader protocol, registry and the read of one document (M15-T04, D-114).

A reader claims a document from its page text (``recognise``) and reads its fields (``read``).
The registry asks every reader: no claim gives no record, one claim gives a record, and two or
more claims give no record, because in doubt DocSearch says nothing. Readers are registered by
constructor injection; a new document type is one reader and one registration, with no edit to
this module. A reader that reads word boxes says so with ``needs_words``; the registry then asks a
word source once, for the pages of ``reader_pages``, after the claim. Errors carry codes only,
never document text.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Final, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    ReadField,
    RecordSource,
)
from docsearch.domain.preview import WordBox

# Raise this when any rule changes what is read, so stored records can be told apart.
# 2: the contract reader reads wider layouts (M15-T20).
# 3: a complete tax code is not joined with the next line (M15-T25).
# 4: invoices without XML are read (M15-T27).
# 5: invoices read wider layouts: spaced amounts, summaries, short labels, scans (M15-T30).
# 6: a party name ends before its representative (M15-T38).
# 7: labels before a tab, bidder and investor headings, wrapped addresses (M15-T39).
# 8: scanned damaged contracts: parties, headings, fixed phrases, next-page tax codes (M15-T40).
# 9: a party whose "(sau đây gọi là Bên B)" wraps onto the next line (M15-T41).
# 10: the role of a heading is the descriptive one in every order; a partly known heading is
#     check; a number label above the title or after "Mã hợp đồng" (M15-T44).
# 11: payment is the payment sentence, not the article; wider value, duration and date labels
#     (M15-T47).
RULES_VERSION: Final = 11
# The pages whose word boxes a reader gets: the first two and the last one.
WORD_PAGES_HEAD: Final = 2


class FieldReaderError(DocSearchError):
    """A reader is invalid for the registry, or returned fields that do not fit a record."""


def _is_page_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


@dataclass(frozen=True, slots=True)
class PageText:
    """The text of one page.

    Attributes:
        number: 1-based page number; 1 or more.
        text: The original text in NFC, one line per line of the page. May be empty.
    """

    number: int
    text: str

    def __post_init__(self) -> None:
        if not _is_page_number(self.number):
            raise ValueError("page number must be 1 or more")
        if not isinstance(self.text, str):
            raise ValueError("page text must be text")


@dataclass(frozen=True, slots=True)
class PageWords:
    """The word boxes of one page, for the readers that read layout (M15-T13).

    Attributes:
        number: 1-based page number; 1 or more.
        words: The words of the page with their rectangles in points, in the page's space.
        width_pt, height_pt: The page size in points; both above zero.
    """

    number: int
    words: tuple[WordBox, ...]
    width_pt: float
    height_pt: float

    def __post_init__(self) -> None:
        if not _is_page_number(self.number):
            raise ValueError("page number must be 1 or more")
        if not isinstance(self.words, tuple) or any(
            not isinstance(word, WordBox) for word in self.words
        ):
            raise ValueError("words must be a tuple of word boxes")
        for size in (self.width_pt, self.height_pt):
            if not (math.isfinite(size) and size > 0):
                raise ValueError("page size must be a positive number of points")


@dataclass(frozen=True, slots=True)
class DocumentText:
    """The pages of one document that a reader may look at.

    Attributes:
        source: Where the text came from (text layer, scan or Word).
        pages: The pages, in order, with unique numbers. The caller decides how many.
        words: Word boxes of some of the pages, in order; empty unless a word source gave them.
            Each number must be the number of one of ``pages``.
    """

    source: RecordSource
    pages: tuple[PageText, ...]
    words: tuple[PageWords, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.source, RecordSource):
            raise ValueError("source must be a record source")
        if not isinstance(self.pages, tuple) or any(
            not isinstance(page, PageText) for page in self.pages
        ):
            raise ValueError("pages must be a tuple of page texts")
        numbers = [page.number for page in self.pages]
        if any(later <= earlier for earlier, later in itertools.pairwise(numbers)):
            raise ValueError("page numbers must be unique and in order")
        _check_words(self.words, set(numbers))


def _check_words(words: tuple[PageWords, ...], numbers: set[int]) -> None:
    """The word pages must be a tuple of page words, unique, in order, and pages of the document."""
    if not isinstance(words, tuple) or any(not isinstance(item, PageWords) for item in words):
        raise ValueError("words must be a tuple of page words")
    word_numbers = [item.number for item in words]
    if any(later <= earlier for earlier, later in itertools.pairwise(word_numbers)):
        raise ValueError("word page numbers must be unique and in order")
    if not set(word_numbers) <= numbers:
        raise ValueError("word pages must be pages of the document")


# Gives the word boxes of the pages asked for (page numbers, in order). Called at most once per
# document, and only for a reader that needs words (see ``DocumentReaderRegistry.read_document``).
type WordSource = Callable[[tuple[int, ...]], tuple[PageWords, ...]]


def reader_pages(doc: DocumentText) -> tuple[int, ...]:
    """The page numbers whose words a reader gets: the first two pages and the last one."""
    numbers = tuple(page.number for page in doc.pages)
    if len(numbers) <= WORD_PAGES_HEAD + 1:
        return numbers
    return (numbers[0], numbers[1], numbers[-1])


class DocumentReader(Protocol):
    """One document type. ``doc_type`` is unique in a registry.

    ``recognise`` says whether the document is of this type; ``read`` returns its fields. A
    reader that finds nothing returns an empty tuple: the type alone is still information.
    A reader that reads word boxes sets the class attribute ``needs_words`` to True; a reader
    without the attribute counts as False.
    """

    doc_type: DocumentType

    def recognise(self, doc: DocumentText) -> bool:
        """True when this reader claims the document."""
        ...

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        """The fields of the document, in any order; none when nothing is found."""
        ...


def check_reader(reader: object) -> None:
    """Raise ``FieldReaderError`` when ``reader`` lacks a document type or its two methods."""
    doc_type = getattr(reader, "doc_type", None)
    if not isinstance(doc_type, DocumentType):
        raise FieldReaderError("reader document type must be a DocumentType")
    for method in ("recognise", "read"):
        if not callable(getattr(reader, method, None)):
            raise FieldReaderError(f"reader has no callable {method}")


def needs_words(reader: object) -> bool:
    """True when the reader says it reads word boxes; a reader without the attribute says no."""
    return getattr(reader, "needs_words", False) is True


def _record_of(
    reader: DocumentReader, doc: DocumentText, fields: tuple[ReadField, ...]
) -> DocumentRecord:
    """Wrap the fields that ``reader`` read from ``doc`` in a record."""
    if not all(isinstance(item, ReadField) for item in fields):
        raise FieldReaderError("reader returned something that is not a read field")
    try:
        return DocumentRecord(
            doc_type=reader.doc_type,
            source=doc.source,
            rules_version=RULES_VERSION,
            fields=tuple(DocumentField(read=item) for item in fields),
        )
    except ValueError as exc:
        raise FieldReaderError("reader returned fields that do not fit a record") from exc


def _record(reader: DocumentReader, doc: DocumentText) -> DocumentRecord:
    """Read the fields of ``doc`` with the one claiming reader and wrap them in a record."""
    return _record_of(reader, doc, tuple(reader.read(doc)))


def _with_words(doc: DocumentText, source: WordSource) -> DocumentText:
    """``doc`` with the word boxes that ``source`` gives for its reader pages."""
    loaded = tuple(source(reader_pages(doc)))
    try:
        return replace(doc, words=loaded)
    except ValueError as exc:
        raise FieldReaderError("word source returned pages that do not fit the document") from exc


class DocumentReaderRegistry:
    """Readers in registration order. Document types are unique; a duplicate is refused."""

    def __init__(self, readers: Iterable[DocumentReader] = ()) -> None:
        self._readers: list[DocumentReader] = []
        for reader in readers:
            self.register(reader)

    def register(self, reader: DocumentReader) -> None:
        """Add a reader. Raises ``FieldReaderError`` for an invalid or duplicate reader."""
        check_reader(reader)
        if any(existing.doc_type is reader.doc_type for existing in self._readers):
            raise FieldReaderError("duplicate document type")
        self._readers.append(reader)

    def doc_types(self) -> tuple[DocumentType, ...]:
        """The document types of the registered readers, in registration order."""
        return tuple(reader.doc_type for reader in self._readers)

    def read_document(
        self, doc: DocumentText, words: WordSource | None = None
    ) -> DocumentRecord | None:
        """The record of ``doc``, or None when no reader or more than one reader claims it.

        ``words`` is asked for the word boxes of the claiming reader's pages, once, and only when
        that reader needs words. Without it such a reader gives a record with no fields.
        """
        claims = [reader for reader in self._readers if reader.recognise(doc)]
        if len(claims) != 1:
            return None
        reader = claims[0]
        if not needs_words(reader):
            return _record(reader, doc)
        if words is None:
            return _record_of(reader, doc, ())
        return _record(reader, _with_words(doc, words))
