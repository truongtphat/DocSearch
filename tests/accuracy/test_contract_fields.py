"""Accuracy of the contract reader on the synthetic contracts (M15-T08).

The contract set is generated (text PDF, Word file and scan of every family; look-alikes too),
every file is read through the product extractors (scans through the Tesseract OCR engine), the
registry claims and reads it, and ``field_eval`` scores the result. Only the tuning group is
asserted: sure precision at least 0.98 for every field; recall over all fields together, as in the
milestone gate, at least 0.90 for text and Word and 0.85 for scans (five scans are too few to hold
each field to a rate);
and document type precision at least 0.98. Per family (text documents): every contract family is
recognised, reaches a recall of at least 0.80 with no wrong sure value, and no look-alike is read.
The held-out group is scored too, but its figures are
neither printed nor asserted: they stay in the report file in the temporary folder.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from typing import Final

import pytest

from docsearch.accuracy.field_eval import DocumentPair, FieldEvaluation, FieldRow, TypeRow, evaluate
from docsearch.accuracy.field_report import write_field_report
from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.extractors.docx import DocxExtractor
from docsearch.extractors.pdf import PdfExtractor
from docsearch.fields.base import DocumentReaderRegistry, DocumentText, PageText
from docsearch.fields.contracts import ContractReader
from docsearch.ocr.base import DEFAULT_DPI, DEFAULT_LANGUAGES, OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.field_pass import MAX_PAGES
from docsearch.text.normalize import to_nfc
from docsearch_testkit.contract_gen import (
    NOT_LEARNED_YET,
    WIDE_CONTRACTS,
    WIDE_LOOK_ALIKES,
    ContractSet,
    generate_contracts,
)
from docsearch_testkit.contract_tuning import TUNING_CONTRACTS
from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS
from docsearch_testkit.field_truth import Split, iter_fields
from docsearch_testkit.look_alikes import (
    GUARANTEE_LOOK_ALIKES,
    SECOND_LOOK_ALIKES,
    TUNING_LOOK_ALIKES,
)
from tests.accuracy.field_support import to_expected

PAGES_READ: Final = MAX_PAGES  # as the field pass does
SEED: Final = 15
PER_FAMILY: Final = 3
TEXT_RECALL: Final = 0.90
SCAN_RECALL: Final = 0.85
FAMILY_RECALL: Final = 0.80
SURE_PRECISION: Final = 0.98
TYPE_PRECISION: Final = 0.98
TUNING: Final = Split.TUNING.value
CONTRACT_FAMILY_NAMES: Final = [
    family.name
    for family in (*TUNING_CONTRACTS, *SECOND_CONTRACTS, *WIDE_CONTRACTS)
    if family.name not in NOT_LEARNED_YET
]
LOOK_ALIKE_FAMILY_NAMES: Final = [
    family.name
    for family in (
        *TUNING_LOOK_ALIKES,
        *SECOND_LOOK_ALIKES,
        *WIDE_LOOK_ALIKES,
        *GUARANTEE_LOOK_ALIKES,
    )
    if family.name not in NOT_LEARNED_YET
]


def _ocr_pages(path: Path) -> tuple[PageText, ...]:
    """The first pages of a scan, OCR'd with the product engine and settings."""
    engine = TesseractEngine()
    settings = OcrSettings(languages=DEFAULT_LANGUAGES, dpi=DEFAULT_DPI)
    numbers = [page.number for page in islice(PdfExtractor().iter_pages(path), PAGES_READ)]
    return tuple(
        PageText(number=number, text=to_nfc(engine.ocr_page(path, number, settings).text))
        for number in numbers
    )


def _text_pages(path: Path, source: RecordSource) -> tuple[PageText, ...]:
    extractor = DocxExtractor() if source is RecordSource.WORD else PdfExtractor()
    pages = islice(extractor.iter_pages(path), PAGES_READ)
    return tuple(PageText(number=page.number, text=to_nfc(page.text or "")) for page in pages)


def _document(path: Path, source: RecordSource) -> DocumentText:
    if source is RecordSource.SCAN:
        return DocumentText(source=source, pages=_ocr_pages(path))
    return DocumentText(source=source, pages=_text_pages(path, source))


def _pairs(root: Path) -> Iterator[DocumentPair]:
    registry = DocumentReaderRegistry((ContractReader(),))
    for path, truth in iter_fields(root):
        if truth.family in NOT_LEARNED_YET:
            continue
        doc = _document(path, truth.source)
        yield to_expected(truth), registry.read_document(doc)


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, ContractSet]:
    root = tmp_path_factory.mktemp("contract_set")
    return root, generate_contracts(root, seed=SEED, per_family=PER_FAMILY, scans_per_family=1)


@pytest.fixture(scope="module")
def evaluation(generated: tuple[Path, ContractSet]) -> FieldEvaluation:
    root, _ = generated
    return evaluate(_pairs(root))


def _tuning_text_pairs_by_family(root: Path, result: ContractSet) -> dict[str, list[DocumentPair]]:
    """The tuning PDF text pairs of every family, read once: family name -> pairs."""
    families = {
        root / item.path: item.family
        for item in result.files
        if item.split is Split.TUNING
        and item.source is RecordSource.TEXT
        and item.family not in NOT_LEARNED_YET
    }
    registry = DocumentReaderRegistry((ContractReader(),))
    grouped: dict[str, list[DocumentPair]] = {}
    for path, truth in iter_fields(root):
        family = families.get(path)
        if family is None:
            continue
        record = registry.read_document(_document(path, truth.source))
        grouped.setdefault(family, []).append((to_expected(truth), record))
    return grouped


@pytest.fixture(scope="module")
def by_family(generated: tuple[Path, ContractSet]) -> dict[str, list[DocumentPair]]:
    root, result = generated
    return _tuning_text_pairs_by_family(root, result)


def _field_rows(evaluation: FieldEvaluation, source: RecordSource) -> list[FieldRow]:
    return [row for row in evaluation.fields if row.group == TUNING and row.source is source]


def _failures(evaluation: FieldEvaluation, source: RecordSource, minimum: float) -> list[str]:
    """One line when the recall over all fields is too low, and per field with wrong sure values."""
    problems: list[str] = []
    totals = [r for r in evaluation.totals if r.group == TUNING and r.source is source]
    assert len(totals) == 1, f"no tuning total for {source.value}"
    recall = totals[0].recall
    if recall is None or recall < minimum:
        problems.append(f"{source.value} recall {recall}")
    for row in _field_rows(evaluation, source):
        sure = row.sure_precision
        if sure is not None and sure < SURE_PRECISION:
            problems.append(f"{source.value} {row.score.name} sure precision {sure:.3f}")
    return problems


@pytest.mark.slow
@pytest.mark.ocr
@pytest.mark.parametrize("source", [RecordSource.TEXT, RecordSource.WORD])
def test_tuning_text_and_word_meet_the_gate(
    evaluation: FieldEvaluation, source: RecordSource
) -> None:
    rows = _field_rows(evaluation, source)
    assert rows, f"no tuning fields scored for {source.value}"
    assert _failures(evaluation, source, TEXT_RECALL) == []


@pytest.mark.slow
@pytest.mark.ocr
def test_tuning_scans_meet_the_recall_gate(evaluation: FieldEvaluation) -> None:
    rows = _field_rows(evaluation, RecordSource.SCAN)
    assert rows, "no tuning fields scored for scans"
    assert _failures(evaluation, RecordSource.SCAN, SCAN_RECALL) == []


@pytest.mark.slow
@pytest.mark.parametrize("name", CONTRACT_FAMILY_NAMES)
def test_contract_family_is_recognised_and_read_as_text(
    by_family: dict[str, list[DocumentPair]], name: str
) -> None:
    pairs = by_family.get(name, [])
    assert pairs, f"no tuning text documents for {name}"
    for _expected, record in pairs:
        assert record is not None and record.doc_type is DocumentType.CONTRACT, name
    assert _failures(evaluate(pairs), RecordSource.TEXT, FAMILY_RECALL) == [], name


@pytest.mark.slow
@pytest.mark.parametrize("name", LOOK_ALIKE_FAMILY_NAMES)
def test_look_alike_family_is_not_read_as_text(
    by_family: dict[str, list[DocumentPair]], name: str
) -> None:
    pairs = by_family.get(name, [])
    assert pairs, f"no tuning text documents for {name}"
    assert all(record is None for _expected, record in pairs), name


@pytest.mark.slow
@pytest.mark.ocr
def test_tuning_document_types_meet_the_precision_gate(evaluation: FieldEvaluation) -> None:
    rows: list[TypeRow] = [row for row in evaluation.types if row.group == TUNING]
    assert rows, "no tuning document types scored"
    low = [
        f"{row.source.value} {row.doc_type.value} precision {row.precision:.3f}"
        for row in rows
        if row.precision is not None and row.precision < TYPE_PRECISION
    ]
    assert low == []


@pytest.mark.slow
@pytest.mark.ocr
def test_report_is_written_to_a_temporary_folder(
    evaluation: FieldEvaluation, tmp_path: Path
) -> None:
    target = tmp_path / "contract_fields.md"
    write_field_report(target, evaluation, title="Contract reader, synthetic set")
    assert "## Document types" in target.read_text(encoding="utf-8")
    assert target.with_suffix(".json").exists()
