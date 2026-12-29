"""Finders on the synthetic tuning contracts: hit rates and OCR-noise safety (M15-T05).

Tuning only: the generated tuning folder, no scans. Failure messages name families and fields.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource, TextSpan
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.certainty import judge
from docsearch.fields.finders import (
    find_amount_in_words,
    find_amounts,
    find_dates,
    find_parties,
    find_tax_codes,
)
from docsearch.fields.finders.base import Found
from docsearch.text.tax_code import parse_tax_code
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import (
    CONTRACT_VALUE,
    END_DATE,
    PARTY_NAME,
    PARTY_TAX_CODE,
    SIGNING_DATE,
    START_DATE,
    FieldTruth,
    Split,
)
from tests.unit.fields.tuning_support import ocr_noise, page_noise, tuning_documents

PER_FAMILY: Final = 3
NOISE_SEEDS: Final = (1, 2, 3)
DATE_RATE: Final = 0.98
AMOUNT_RATE: Final = 0.98
TAX_RATE: Final = 0.98
PARTY_RATE: Final = 0.95
DATE_FIELDS: Final = (SIGNING_DATE, START_DATE, END_DATE)
AMOUNT_FIELDS: Final = (CONTRACT_VALUE,)
TAX_FIELDS: Final = (PARTY_TAX_CODE,)
PARTY_FIELDS: Final = (PARTY_NAME,)


@dataclass(frozen=True, slots=True)
class _Item:
    kind: str  # "date", "amount", "tax" or "party"
    value: object
    doubts: tuple[str, ...]


def _items(doc: DocumentText) -> list[_Item]:
    """Every find of the document, over its pages, with its kind, value and doubts."""
    items: list[_Item] = []
    for item in doc.pages:
        page = PageText(item.number, item.text)
        items += [_Item("date", f.value, f.doubts) for f in find_dates(page)]
        items += [_Item("amount", f.value, f.doubts) for f in find_amounts(page)]
        items += [_Item("amount", f.value, f.doubts) for f in find_amount_in_words(page)]
        items += [_Item("tax", f.value, f.doubts) for f in find_tax_codes(page)]
        items += [_Item("party", p.name, p.doubts) for p in find_parties(page)]
    return items


def _truth_pairs(
    pairs: Iterable[tuple[FieldTruth, DocumentText]], names: tuple[str, ...]
) -> list[tuple[str, object, set[_Item]]]:
    """For each truth field of ``names``: its kind, its value, and the finds of its document."""
    rows: list[tuple[str, object, set[_Item]]] = []
    for truth, doc in pairs:
        found = _items(doc)
        for field in truth.fields:
            if field.name in names:
                rows.append((truth.family, _canonical(field.name, field.value), set(found)))
    return rows


def _canonical(name: str, value: object) -> object:
    """The value as the finder reports it: a tax code is its canonical digits."""
    if name == PARTY_TAX_CODE:
        parsed = parse_tax_code(str(value))
        assert parsed is not None, "truth tax code must be a valid form"
        return parsed.digits
    return value


def _hit_rate(rows: list[tuple[str, object, set[_Item]]], kind: str) -> tuple[int, int]:
    hits = 0
    for _family, value, found in rows:
        hits += any(item.kind == kind and item.value == value for item in found)
    return hits, len(rows)


@pytest.fixture(scope="module")
def tuning_pairs(tmp_path_factory: pytest.TempPathFactory) -> list[tuple[FieldTruth, DocumentText]]:
    root = tmp_path_factory.mktemp("finder_tuning")
    generate_contracts(root, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.TUNING,))
    pairs = list(tuning_documents(root))
    assert all(truth.source is not RecordSource.SCAN for truth, _doc in pairs)
    return pairs


def test_dates_are_found_in_at_least_98_percent_of_the_documents(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]],
) -> None:
    rows = _truth_pairs(tuning_pairs, DATE_FIELDS)
    hits, total = _hit_rate(rows, "date")
    assert total > 0
    assert hits >= DATE_RATE * total, f"dates found {hits} of {total}"


def test_amounts_are_found_in_at_least_98_percent_of_the_documents(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]],
) -> None:
    rows = _truth_pairs(tuning_pairs, AMOUNT_FIELDS)
    hits, total = _hit_rate(rows, "amount")
    assert total > 0
    assert hits >= AMOUNT_RATE * total, f"amounts found {hits} of {total}"


def test_tax_codes_are_found_in_at_least_98_percent_of_the_documents(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]],
) -> None:
    rows = _truth_pairs(tuning_pairs, TAX_FIELDS)
    hits, total = _hit_rate(rows, "tax")
    assert total > 0
    assert hits >= TAX_RATE * total, f"tax codes found {hits} of {total}"


def test_party_names_are_found_in_at_least_95_percent_of_the_documents(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]],
) -> None:
    rows = _truth_pairs(tuning_pairs, PARTY_FIELDS)
    hits, total = _hit_rate(rows, "party")
    assert total > 0
    assert hits >= PARTY_RATE * total, f"party names found {hits} of {total}"


def _noisy(doc: DocumentText, seed: int) -> DocumentText:
    pages = []
    for item in doc.pages:
        text = ocr_noise(item.text, seed)
        if item.number == 1:
            text = page_noise(text, seed)
        pages.append(PageText(item.number, text))
    return DocumentText(source=doc.source, pages=tuple(pages))


@pytest.mark.parametrize("seed", NOISE_SEEDS)
def test_no_undoubted_find_has_a_value_absent_from_the_clean_text(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]], seed: int
) -> None:
    for truth, doc in tuning_pairs:
        clean = {(item.kind, item.value) for item in _items(doc)}
        for item in _items(_noisy(doc, seed)):
            if item.kind == "party" or item.doubts:
                continue
            assert (item.kind, item.value) in clean, (
                f"family {truth.family}: an undoubted {item.kind} find is not in the clean text"
            )


@pytest.mark.parametrize("seed", NOISE_SEEDS)
def test_every_doubted_find_is_check_in_the_tuning_set(
    tuning_pairs: list[tuple[FieldTruth, DocumentText]], seed: int
) -> None:
    for truth, doc in tuning_pairs:
        for item in _items(_noisy(doc, seed)):
            if not item.doubts:
                continue
            found = Found(
                value=item.value, raw="x", page=1, span=TextSpan(0, 1), doubts=item.doubts
            )
            level, _reasons = judge(found, source=RecordSource.TEXT, labelled=True, agrees=True)
            assert level is FieldLevel.CHECK, f"family {truth.family}: a doubted find is sure"
