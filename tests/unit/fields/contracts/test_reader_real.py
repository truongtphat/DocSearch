"""The contract reader on the realistic tuning families (M15-T44, M15-T46): the ``real_*`` families.

Tuning only: the generated tuning folder, text PDFs and Word files, and the same documents with
OCR-like letter errors and scan-like lines added (read as scans). The six header and party fields
(contract number, signing date, party role, party name, party tax code) must be found at a recall of
at least ``RECALL_FLOOR`` and their sure values must be right at ``SURE_PRECISION_FLOOR``. Every
contract is recognised, every look-alike is refused, and a noisy copy never gives a wrong sure
value.
Nothing here prints document text; a failure names the source, the field and the rate.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Final

import pytest

from docsearch.accuracy.field_eval import DocumentPair, FieldEvaluation, FieldRow, evaluate
from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import DocumentReaderRegistry, DocumentText, PageText
from docsearch.fields.contracts import ContractReader
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.contract_real_families import REAL_FAMILIES
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from tests.accuracy.field_support import to_expected
from tests.unit.fields.tuning_support import ocr_noise, page_noise, page_texts

PER_FAMILY: Final = 3
# The realistic families, by name: they are read whatever ``NOT_LEARNED_YET`` holds.
REAL_NAMES: Final = frozenset(family.name for family in REAL_FAMILIES)
NOISE_SEEDS: Final = (1, 2, 3)
RECALL_FLOOR: Final = 0.95
SURE_PRECISION_FLOOR: Final = 0.98
TUNING: Final = Split.TUNING.value
SIX_FIELDS: Final = frozenset(
    {"contract_number", "signing_date", "party_role", "party_name", "party_tax_code"}
)
_WORD_SOURCES: Final = (RecordSource.TEXT, RecordSource.WORD)


@pytest.fixture(scope="module")
def real_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("real_tuning_set")
    generate_contracts(root, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.TUNING,))
    return root


def _unlearned_documents(root: Path) -> Iterator[tuple[FieldTruth, DocumentText]]:
    """Text and Word documents of the realistic tuning families (their names, not a list)."""
    for doc, truth in iter_fields(root / TUNING):
        if truth.split is not Split.TUNING or truth.source not in _WORD_SOURCES:
            continue
        if truth.family not in REAL_NAMES:
            continue
        yield truth, DocumentText(source=truth.source, pages=page_texts(doc, truth.source))


def _noisy(doc: DocumentText, seed: int) -> DocumentText:
    """The pages with OCR-like letter errors; page 1 also gets scan-like lines above its text."""
    pages: list[PageText] = []
    for page in doc.pages:
        text = ocr_noise(page.text, seed)
        if page.number == 1:
            text = page_noise(text, seed)
        pages.append(PageText(number=page.number, text=text))
    return DocumentText(source=RecordSource.SCAN, pages=tuple(pages))


def _pairs(root: Path, noise_seed: int | None = None) -> Iterator[DocumentPair]:
    registry = DocumentReaderRegistry((ContractReader(),))
    for truth, doc in _unlearned_documents(root):
        expected = to_expected(truth)
        text = doc
        if noise_seed is not None:
            text = _noisy(doc, noise_seed)
            expected = replace(expected, source=RecordSource.SCAN)
        yield expected, registry.read_document(text)


def _six_rows(evaluation: FieldEvaluation, source: RecordSource | None) -> list[FieldRow]:
    return [
        row
        for row in evaluation.fields
        if row.group == TUNING and row.source is source and row.score.name in SIX_FIELDS
    ]


def _recall_problems(rows: list[FieldRow], label: str) -> list[str]:
    return [
        f"{label} {row.score.name} recall {row.recall:.3f}"
        for row in rows
        if row.recall is not None and row.recall < RECALL_FLOOR
    ]


def _sure_problems(rows: list[FieldRow], label: str) -> list[str]:
    return [
        f"{label} {row.score.name} sure precision {row.sure_precision:.3f}"
        for row in rows
        if row.sure_precision is not None and row.sure_precision < SURE_PRECISION_FLOOR
    ]


@pytest.mark.parametrize("source", _WORD_SOURCES)
def test_unlearned_families_read_six_fields_at_the_floors(
    real_root: Path, source: RecordSource
) -> None:
    evaluation = evaluate(pair for pair in _pairs(real_root) if pair[0].source is source)
    rows = _six_rows(evaluation, source)
    assert {row.score.name for row in rows} == SIX_FIELDS
    problems = _recall_problems(rows, source.value) + _sure_problems(rows, source.value)
    assert problems == []


def test_every_unlearned_contract_is_recognised_and_every_look_alike_refused(
    real_root: Path,
) -> None:
    evaluation = evaluate(_pairs(real_root))
    contracts = [row for row in evaluation.types if row.group == TUNING]
    assert contracts
    assert all(row.right == row.expected == row.read for row in contracts)
    refused = [truth for truth, _ in _unlearned_documents(real_root) if truth.doc_type is None]
    assert refused, "no look-alike of the unlearned families was read"
    registry = DocumentReaderRegistry((ContractReader(),))
    accepted = [
        truth.family
        for truth, doc in _unlearned_documents(real_root)
        if truth.doc_type is None and registry.read_document(doc) is not None
    ]
    assert accepted == []


@pytest.mark.parametrize("seed", NOISE_SEEDS)
def test_noisy_scan_like_unlearned_text_never_gives_a_wrong_sure_value(
    real_root: Path, seed: int
) -> None:
    evaluation = evaluate(_pairs(real_root, noise_seed=seed))
    rows = _six_rows(evaluation, RecordSource.SCAN)
    assert rows, "no noisy unlearned fields scored"
    assert _sure_problems(rows, f"noise {seed}") == []
    assert all(row.sure_fp == 0 for row in rows)
