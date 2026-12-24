"""Document reader protocol, registry and the read of one document (M15-T04, D-114).

A reader claims a document from its page text (``recognise``) and reads its fields (``read``).
The registry asks every reader: no claim gives no record, one claim gives a record, and two or
more claims give no record, because in doubt DocSearch says nothing. Readers are registered by
constructor injection; a new document type is one reader and one registration, with no edit to
this module. Errors carry codes only, never document text.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    ReadField,
    RecordSource,
)

# Raise this when any rule changes what is read, so stored records can be told apart.
# 2: the contract reader reads wider layouts (M15-T20).
# 3: a complete tax code is not joined with the next line (M15-T25).
RULES_VERSION: Final = 3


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
class DocumentText:
    """The pages of one document that a reader may look at.

    Attributes:
        source: Where the text came from (text layer, scan or Word).
        pages: The pages, in order, with unique numbers. The caller decides how many.
    """

    source: RecordSource
    pages: tuple[PageText, ...]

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


class DocumentReader(Protocol):
    """One document type. ``doc_type`` is unique in a registry.

    ``recognise`` says whether the document is of this type; ``read`` returns its fields. A
    reader that finds nothing returns an empty tuple: the type alone is still information.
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


def _record(reader: DocumentReader, doc: DocumentText) -> DocumentRecord:
    """Read the fields of ``doc`` with the one claiming reader and wrap them in a record."""
    fields = tuple(reader.read(doc))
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

    def read_document(self, doc: DocumentText) -> DocumentRecord | None:
        """The record of ``doc``, or None when no reader or more than one reader claims it."""
        claims = [reader for reader in self._readers if reader.recognise(doc)]
        if len(claims) != 1:
            return None
        return _record(claims[0], doc)
