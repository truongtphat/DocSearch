"""Readers of the generated contracts for the M15-T02 tests, independent of the generator.

Text comes from PyMuPDF (PDF) and the product Word extractor; amounts and dates are re-read from
the raw passage by the small parsers here, which do not use the generator's formatting.
"""

# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.extractors.docx import DocxExtractor
from docsearch.text.normalize import to_nfc
from docsearch_testkit.contract_gen import ContractFile, ContractSet
from docsearch_testkit.field_truth import TruthField, read_fields

LAW_TEXT = "Luật số 91/2015/QH13"
AMOUNT_RE = re.compile(r"\d{1,3}(?:\.\d{3})+ (?:đồng|VNĐ)|USD [\d,]+\.\d{2}")
DATE_RE = re.compile(r"ngày \d{2} tháng \d{1,2} năm \d{4}|\d{2}/\d{2}/\d{4}")
LONG_DATE_RE = re.compile(r"ngày (\d{2}) tháng (\d{1,2}) năm (\d{4})")
SHORT_DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
ENGLISH_DATE_RE = re.compile(r"(\d{1,2}) ([A-Z][a-z]+) (\d{4})")
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
USD_RE = re.compile(r"USD ([\d,]+\.\d{2})")
VND_RE = re.compile(r"(\d{1,3}(?:\.\d{3})+)")
CURRENCY_OF = {"đồng": "VND", "VNĐ": "VND", "VND": "VND", "USD": "USD"}


def _pdf_pages(path: Path) -> list[str]:
    doc = pymupdf.open(str(path))
    try:
        return [to_nfc(page.get_text()) for page in doc]
    finally:
        doc.close()


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _docx_text(path: Path) -> str:
    pages = DocxExtractor().iter_pages(path)
    return _collapse(" ".join(to_nfc(page.text) for page in pages if page.text is not None))


def _pdf_text(root: Path, item: ContractFile) -> str:
    return _collapse(" ".join(_pdf_pages(root / item.path)))


def _truth_of(root: Path, item: ContractFile) -> tuple[TruthField, ...]:
    return read_fields(root / item.path).fields


def _named(fields: tuple[TruthField, ...], name: str, index: int = 0) -> TruthField | None:
    for item in fields:
        if item.name == name and item.index == index:
            return item
    return None


def _contracts_all(result: ContractSet) -> list[ContractFile]:
    """Every contract document of the set, PDF and Word alike."""
    return [item for item in result.files if item.doc_type is DocumentType.CONTRACT]


def _contracts(
    result: ContractSet, family: str, source: RecordSource = RecordSource.TEXT
) -> list[ContractFile]:
    """Contracts of ``family`` written as ``source`` (PDF text layer by default)."""
    return [
        item
        for item in result.files
        if item.family == family
        and item.doc_type is DocumentType.CONTRACT
        and item.source is source
    ]


def _parse_date(raw: str) -> date:
    found = LONG_DATE_RE.search(raw) or SHORT_DATE_RE.search(raw)
    if found is not None:
        return date(int(found.group(3)), int(found.group(2)), int(found.group(1)))
    english = ENGLISH_DATE_RE.search(raw)
    assert english is not None and english.group(2) in _MONTHS, raw
    month = _MONTHS.index(english.group(2)) + 1
    return date(int(english.group(3)), month, int(english.group(1)))


def _parse_amount(raw: str) -> Decimal:
    usd = USD_RE.search(raw)
    if usd is not None:
        return Decimal(usd.group(1).replace(",", ""))
    vnd = VND_RE.search(raw)
    assert vnd is not None, raw
    return Decimal(vnd.group(1).replace(".", ""))
