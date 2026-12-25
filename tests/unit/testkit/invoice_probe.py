"""Checks of one generated invoice (M15-T19), shared by the invoice layout and gate tests.

``check_document`` reads the PDF with PyMuPDF and compares it with the fields sidecar. It returns
the problems it finds (a list of short sentences without document text), so a failing test shows
which rule broke. Values are compared as typed: dates by their day, month and year, amounts by
their number, words and names as written, tax codes by their digits and the checksum.
"""

from __future__ import annotations

import random
import re
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.tax_code import check_digit
from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    BUYER_NAME,
    BUYER_TAX_CODE,
    CURRENCY,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    TOTAL,
    FieldTruth,
    TruthField,
)
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_look import CURRENCY_OF_MARKER
from docsearch_testkit.invoice_page import PlacedText, pages_pdf
from docsearch_testkit.invoice_real_parts import REAL_CURRENCY_OF_MARKER

TAX_FIELDS: frozenset[str] = frozenset({SELLER_TAX_CODE, BUYER_TAX_CODE})
NAME_FIELDS: frozenset[str] = frozenset({SELLER_NAME, BUYER_NAME})
OVERLAP_PT = 0.5
SEED = "19"
# What a printed page shows, by its text alone (the check reads the drawn texts, not a reader).
PRINTED_MARKS: tuple[str, ...] = ("đ", "đồng", "VNĐ", "VND", "USD")
FORM_LABEL = re.compile(r"(?i)mẫu số|^mẫu \d")
JOINED_SERIAL = re.compile(r"\d[A-Z]\d{2}[A-Z]{3}")
SERIAL_LABEL = re.compile(r"(?i)ký hiệu")
PRINTED_DATE = re.compile(r"\d{1,2}[/-]\d{1,2}[/-]\d{4}|tháng \d{1,2} năm \d{4}")


def collapse(text: str) -> str:
    """Whitespace collapsed to single spaces, as a passage is compared."""
    return " ".join(text.split())


def digits(text: str) -> str:
    """The digits of ``text``, in order."""
    return "".join(ch for ch in text if ch.isdigit())


def amount_of(raw: str) -> Decimal:
    """The number written in ``raw``: a last group of two digits is decimals, else thousands."""
    groups = re.findall(r"\d+", raw)
    if len(groups) > 1 and len(groups[-1]) == 2:
        return Decimal("".join(groups[:-1]) + "." + groups[-1])
    return Decimal("".join(groups))


def date_of(raw: str) -> tuple[int, ...]:
    """The numbers of a written date, in order: (day, month, year) for every form used."""
    return tuple(int(group) for group in re.findall(r"\d+", raw))


def tax_problem(value: str) -> str | None:
    """Why a tax code is not deliberately wrong: None when its check digit fails, as required."""
    code = digits(value)
    if len(code) < 10:
        return "a tax code has fewer than ten digits"
    if check_digit(code[:9]) == int(code[9]):
        return "a tax code passes the checksum"
    return None


def _currency_problem(item: TruthField) -> str | None:
    """A currency is written as a line's code or as a marker after an amount."""
    if {**CURRENCY_OF_MARKER, **REAL_CURRENCY_OF_MARKER}.get(item.raw) == item.value:
        return None
    return "a currency differs from its value"


def _words_problem(item: TruthField) -> str | None:
    """Words are compared without their case: the value is the lower-case spelling."""
    same = collapse(item.raw).casefold() == collapse(str(item.value)).casefold()
    return None if same else "words differ from their value"


def _typed_problem(item: TruthField) -> str | None:
    """The problem of a value that is an amount, a date, a tax code or a text."""
    value = item.value
    if isinstance(value, Decimal):
        return None if amount_of(item.raw) == value else "an amount differs from its value"
    if isinstance(value, date):
        expected = (value.day, value.month, value.year)
        return None if date_of(item.raw) == expected else "a date differs from its value"
    if item.name in TAX_FIELDS:
        return _tax_problem_of(item.raw, value)
    if item.name in NAME_FIELDS and collapse(value).startswith(f"{collapse(item.raw)} "):
        return None  # a name that wraps: its passage is the first line
    return None if collapse(item.raw) == collapse(value) else "text differs from its value"


def _tax_problem_of(raw: str, value: str) -> str | None:
    if digits(raw) != digits(value):
        return "a tax code differs from its value"
    return tax_problem(value)


def _value_problem(item: TruthField) -> str | None:
    if item.name == CURRENCY:
        return _currency_problem(item)
    if item.name == AMOUNT_IN_WORDS:
        return _words_problem(item)
    return _typed_problem(item)


def value_problems(truth: FieldTruth) -> list[str]:
    """Each field's written passage agrees with its typed value; tax codes fail the checksum."""
    found = []
    for item in truth.fields:
        problem = _value_problem(item)
        if problem is not None:
            found.append(f"{item.name}: {problem}")
    return found


def _words_overlap(first: tuple[float, ...], second: tuple[float, ...]) -> bool:
    width = min(first[2], second[2]) - max(first[0], second[0])
    height = min(first[3], second[3]) - max(first[1], second[1])
    return width > OVERLAP_PT and height > OVERLAP_PT


def _layout_of(page: pymupdf.Page) -> Iterator[str]:
    """Problems of one page; words are compared only with the words on their own lines."""
    rect = page.rect
    words = sorted(page.get_text("words"), key=lambda word: word[1])
    for word in words:
        if word[0] < rect.x0 or word[1] < rect.y0 or word[2] > rect.x1 or word[3] > rect.y1:
            yield "a word is outside the page"
    for index, first in enumerate(words):
        for second in words[index + 1 :]:
            if second[1] >= first[3]:
                break
            if _words_overlap(first[:4], second[:4]):
                yield "two words overlap"
                return


def layout_problems(path: Path) -> list[str]:
    """No word outside its page and no two words overlapping, on any page."""
    doc = pymupdf.open(str(path))
    try:
        found = [problem for page in doc for problem in _layout_of(page)]
    finally:
        doc.close()
    return sorted(set(found))


def passage_problems(path: Path, truth: FieldTruth) -> list[str]:
    """Each field's passage is found as one passage on its page (spaces collapsed)."""
    doc = pymupdf.open(str(path))
    try:
        pages = [collapse(page.get_text()) for page in doc]
        found = []
        for item in truth.fields:
            if item.page > len(pages):
                found.append(f"{item.name}: page is missing")
            elif collapse(item.raw) not in pages[item.page - 1]:
                found.append(f"{item.name}: passage is not on its page")
    finally:
        doc.close()
    return found


def check_document(path: Path, truth: FieldTruth) -> list[str]:
    """Every problem of one generated text PDF against its truth; an empty list means none."""
    return passage_problems(path, truth) + value_problems(truth) + layout_problems(path)


def check_draft(draft: InvoiceDraft, folder: Path) -> list[str]:
    """Write the PDF of ``draft`` into ``folder`` and check it against its own truth."""
    pdf = folder / f"{draft.family}.pdf"
    pdf.write_bytes(pages_pdf(draft.pages))
    truth = FieldTruth(
        file=pdf.name,
        doc_type=draft.doc_type,
        family=draft.family,
        split=draft.split,
        source=RecordSource.TEXT,
        fields=draft.fields(),
    )
    return check_document(pdf, truth)


def draw_document(family: InvoiceFamily, n: int) -> InvoiceDraft:
    """Document ``n`` of ``family``, drawn as the generator draws it (same seed, same bytes)."""
    return family.draft(random.Random(f"{SEED}:{family.name}:{n}"))


def _text_problems(placed: PlacedText, names: frozenset[str]) -> Iterator[str]:
    """What one printed text shows that the truth of the document lacks."""
    text = placed.text
    is_total = any(piece.name == TOTAL for piece in placed.fields)
    if is_total and text.endswith(PRINTED_MARKS) and CURRENCY not in names:
        yield "a total with a mark has no currency field"
    if (FORM_LABEL.search(text) or JOINED_SERIAL.search(text)) and INVOICE_FORM not in names:
        yield "a form label or joined serial has no form field"
    if SERIAL_LABEL.search(text) and INVOICE_SERIAL not in names:
        yield "a serial label has no serial field"
    if PRINTED_DATE.search(text) and ISSUE_DATE not in names:
        yield "a printed date has no date field"


def printed_problems(draft: InvoiceDraft) -> list[str]:
    """What the printed pages show that the truth lacks; empty when the truth is complete.

    Every invoice needs its number and its total. A look-alike has no fields and is not checked.
    Messages name the rule, never the document.
    """
    if draft.doc_type is not DocumentType.INVOICE:
        return []
    names = frozenset(item.name for item in draft.fields())
    found: list[str] = []
    if INVOICE_NUMBER not in names:
        found.append("an invoice has no number field")
    if TOTAL not in names:
        found.append("an invoice has no total field")
    for page in draft.pages:
        for placed in page.texts:
            found.extend(_text_problems(placed, names))
    return sorted(set(found))
