"""Helpers of the feature checks of the tuning invoice families (M15-T19).

Every feature check reads a drawn draft (never the PDF): the placed texts with their positions,
the rules and the written passages. A check is a function of the draft that says whether the
feature is visible on it. The helpers here find placed texts by field name and by text; the
checks themselves are in ``invoice_features_parts`` and ``invoice_features_totals``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import date
from typing import Final

from docsearch.domain.document_fields import FieldValue
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    TOTAL,
)
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_page import FieldPiece, PlacedText, Rule

Check = Callable[[InvoiceDraft], bool]
BESIDE_X: Final = 300.0
PARTY_FIELDS: Final = (SELLER_NAME, BUYER_NAME, SELLER_TAX_CODE, BUYER_TAX_CODE)
TOLERANCE: Final = 0.01


def placed_texts(draft: InvoiceDraft) -> Iterator[tuple[int, PlacedText]]:
    """Every placed text with its 1-based page number."""
    for number, page in enumerate(draft.pages, start=1):
        for placed in page.texts:
            yield number, placed


def fields_named(draft: InvoiceDraft, name: str) -> list[tuple[int, PlacedText, FieldPiece]]:
    """Every occurrence of the field ``name``: its page, placed text and piece."""
    return [
        (number, placed, piece)
        for number, placed in placed_texts(draft)
        for piece in placed.fields
        if piece.name == name
    ]


def first_field(draft: InvoiceDraft, name: str) -> tuple[int, PlacedText, FieldPiece] | None:
    """The first occurrence of the field ``name``, or None."""
    found = fields_named(draft, name)
    return found[0] if found else None


def raw_of(draft: InvoiceDraft, name: str) -> str | None:
    """The written passage of the first field ``name``, or None."""
    found = first_field(draft, name)
    return found[2].raw if found else None


def must_raw(draft: InvoiceDraft, name: str) -> str:
    """The written passage of a field that every draft of the family has."""
    raw = raw_of(draft, name)
    assert raw is not None, name
    return raw


def value_of(draft: InvoiceDraft, name: str) -> FieldValue:
    """The typed value of the first field ``name``; the field must exist."""
    found = first_field(draft, name)
    assert found is not None, name
    return found[2].value


def texts_of(draft: InvoiceDraft) -> list[str]:
    """The text of every placed text, in drawing order."""
    return [placed.text for _, placed in placed_texts(draft)]


def any_text(draft: InvoiceDraft, *needles: str) -> bool:
    """True when one placed text contains every needle."""
    return any(all(part in text for part in needles) for text in texts_of(draft))


def party_fields(draft: InvoiceDraft) -> list[tuple[PlacedText, FieldPiece]]:
    """Every placed text that holds a party field, with the piece."""
    return [
        (placed, piece)
        for _, placed in placed_texts(draft)
        for piece in placed.fields
        if piece.name in PARTY_FIELDS
    ]


def boxed_rules(draft: InvoiceDraft) -> list[Rule]:
    """Every rectangle of the draft."""
    return [rule for page in draft.pages for rule in page.rules if rule.boxed]


def total_value_raw(draft: InvoiceDraft) -> str:
    """The written total, marker included."""
    return must_raw(draft, TOTAL)


def issue_day(draft: InvoiceDraft) -> date:
    """The issue date of the draft (its typed value)."""
    value = value_of(draft, ISSUE_DATE)
    assert isinstance(value, date)
    return value
