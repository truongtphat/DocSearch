"""The contract reader on the tuning families (M15-T08): values read, sure values right, noise safe.

Tuning only: the generated tuning folder, text PDFs and Word files, and the same documents with
OCR-like letter errors and scan-like lines added (read as scans). Held-out families are never read
here. A failure names the source, the field and the rate. The reader must never give a wrong value
the level ``sure``; a missing value is acceptable.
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
from docsearch_testkit.field_truth import Split
from tests.accuracy.field_support import to_expected
from tests.unit.fields.tuning_support import ocr_noise, page_noise, tuning_documents

PER_FAMILY: Final = 3
NOISE_SEEDS: Final = (1, 2, 3)
RECALL_FLOOR: Final = 0.95
SURE_PRECISION_FLOOR: Final = 0.98
TUNING: Final = Split.TUNING.value


@pytest.fixture(scope="module")
def tuning_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("tuning_set")
    generate_contracts(root, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.TUNING,))
    return root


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
    for truth, doc in tuning_documents(root):
        if truth.doc_type is None:
            continue
        expected = to_expected(truth)
        text = doc
        if noise_seed is not None:
            text = _noisy(doc, noise_seed)
            expected = replace(expected, source=RecordSource.SCAN)
        yield expected, registry.read_document(text)


def _rows(evaluation: FieldEvaluation, source: RecordSource | None) -> list[FieldRow]:
    return [row for row in evaluation.fields if row.group == TUNING and row.source is source]


def _recall_problems(rows: list[FieldRow], label: str) -> list[str]:
    problems: list[str] = []
    for row in rows:
        if row.recall is not None and row.recall < RECALL_FLOOR:
            problems.append(f"{label} {row.score.name} recall {row.recall:.3f}")
    return problems


def _sure_problems(rows: list[FieldRow], label: str) -> list[str]:
    problems: list[str] = []
    for row in rows:
        if row.sure_precision is not None and row.sure_precision < SURE_PRECISION_FLOOR:
            problems.append(f"{label} {row.score.name} sure precision {row.sure_precision:.3f}")
    return problems


@pytest.mark.parametrize("source", [RecordSource.TEXT, RecordSource.WORD])
def test_tuning_text_and_word_read_their_values_and_sure_values_are_right(
    tuning_root: Path, source: RecordSource
) -> None:
    evaluation = evaluate(pair for pair in _pairs(tuning_root) if pair[0].source is source)
    rows = _rows(evaluation, source)
    assert rows, f"no tuning fields scored for {source.value}"
    problems = _recall_problems(rows, source.value) + _sure_problems(rows, source.value)
    assert problems == []


def test_every_tuning_contract_is_recognised_as_a_contract(tuning_root: Path) -> None:
    evaluation = evaluate(_pairs(tuning_root))
    contracts = [row for row in evaluation.types if row.group == TUNING]
    assert contracts
    assert all(row.right == row.expected == row.read for row in contracts)


@pytest.mark.parametrize("seed", NOISE_SEEDS)
def test_noisy_scan_like_tuning_text_never_gives_a_wrong_sure_value(
    tuning_root: Path, seed: int
) -> None:
    evaluation = evaluate(_pairs(tuning_root, noise_seed=seed))
    rows = _rows(evaluation, RecordSource.SCAN)
    assert rows, "no noisy tuning fields scored"
    assert _sure_problems(rows, f"noise {seed}") == []
    assert all(row.sure_fp == 0 for row in rows)
