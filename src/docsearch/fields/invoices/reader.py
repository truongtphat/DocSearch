"""The invoice reader (M15-T13): claims an invoice without XML, reads its fields from word boxes.

``recognise`` is ``is_invoice``, from the page text alone. ``read`` lays the pages out once
(``build_context``) and reads the heading, the parties and the totals. The reader needs word
boxes, so the registry asks a word source for the pages of ``reader_pages``. Levels come only
from ``judge``, through ``judging.read_field``. The reader is not registered in the product yet
(M15-T27). Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from typing import Final

from docsearch.domain.document_fields import DocumentType, ReadField
from docsearch.fields.base import DocumentText
from docsearch.fields.invoices.context import OCR_CONFIDENCE_LIMIT, build_context
from docsearch.fields.invoices.heading import read_heading
from docsearch.fields.invoices.parties import read_parties
from docsearch.fields.invoices.recognise import is_invoice
from docsearch.fields.invoices.totals import read_totals

DEFAULT_LIMIT: Final = OCR_CONFIDENCE_LIMIT


class InvoiceReader:
    """The reader of invoices: one document type. ``confidence_limit`` is the OCR word
    confidence (0-100) that a scan's name, number, serial or form needs to be sure."""

    doc_type: DocumentType = DocumentType.INVOICE
    needs_words: bool = True

    def __init__(self, confidence_limit: float = DEFAULT_LIMIT) -> None:
        self._limit = confidence_limit

    def recognise(self, doc: DocumentText) -> bool:
        """True when page 1 carries an invoice title and two other invoice signs."""
        return is_invoice(doc)

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        """Every field of the invoice that the word boxes of its pages give, in a fixed order."""
        ctx = build_context(doc)
        fields: list[ReadField] = []
        fields += read_heading(ctx, self._limit)
        fields += read_parties(ctx, self._limit)
        fields += read_totals(ctx, self._limit)
        return tuple(fields)
