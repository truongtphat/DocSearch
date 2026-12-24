"""The field pass on generated tuning invoices, with the real services (M15-T27).

The set is generated in a temporary folder (tuning split only, one document per family, two
families). Only the documents are copied to the folder that is indexed, not their sidecars. The
text invoices are indexed by the real indexing service and read by the field pass with the real
PDF previewer. The scanned invoices need Tesseract (marker ``ocr``): the real OCR pass runs first.
Every invoice must give its type and its total as the truth says, and every field a box. A text
invoice must also give its number. OCR may damage a label of a scan, so a value may be missing
there, but a value marked sure must be right.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

from docsearch.accuracy.field_eval import same_value
from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldLevel,
    RecordSource,
)
from docsearch.extractors.preview_pdf import PdfPagePreviewer
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices import InvoiceReader
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.base import OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.field_pass import FieldPass
from docsearch.services.field_words import FieldWords
from docsearch.services.preview_boxes import PageBoxes
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from docsearch_testkit.invoice_gen import NOT_LEARNED_YET, generate_invoices
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, skip_without_tesseract
from tests.integration.pass_two_support import index_once, ocr_pass_with, settings_for

SEED = 27
FAMILIES = 2
CHECKED = {
    RecordSource.TEXT: ("invoice_number", "total"),
    RecordSource.SCAN: ("total",),
}


def _generate(folder: Path, *, scans: int) -> list[tuple[Path, FieldTruth]]:
    """The tuning invoices of the generator (one per family) and their truth."""
    generate_invoices(
        folder, seed=SEED, per_family=1, scans_per_family=scans, splits=(Split.TUNING,)
    )
    return [
        (path, truth)
        for path, truth in iter_fields(folder / Split.TUNING.value)
        if truth.doc_type is DocumentType.INVOICE and truth.family not in NOT_LEARNED_YET
    ]


def _copy_chosen(
    items: Iterable[tuple[Path, FieldTruth]], real: Path, *, source: RecordSource
) -> dict[str, FieldTruth]:
    """Copy the documents of ``source`` from the first two families into ``real``; their truth."""
    chosen = [(path, truth) for path, truth in items if truth.source is source]
    families = sorted({truth.family for _path, truth in chosen})[:FAMILIES]
    real.mkdir()
    truths: dict[str, FieldTruth] = {}
    for path, truth in chosen:
        if truth.family in families:
            shutil.copy(path, real / path.name)
            truths[path.name] = truth
    return truths


def _one_worker(db: Path) -> Callable[[OcrSettings], OcrWorkerPool]:
    """The OCR pool of the real pass: one Tesseract worker."""

    def make(ocr: OcrSettings) -> OcrWorkerPool:
        return OcrWorkerPool(db, TesseractEngine.name, ocr, workers=1)

    return make


def _field_pass(db: Path) -> FieldPass:
    words = FieldWords(PdfPagePreviewer(), PageBoxes(TesseractEngine(), OcrSettings()))
    registry = DocumentReaderRegistry((ContractReader(), InvoiceReader()))
    return FieldPass(lambda: open_migrated_index(db), registry, words=words)


def _stored_record(db: Path, real: Path, name: str) -> DocumentRecord:
    conn = open_migrated_index(db)
    try:
        file_row = FileRepository(conn).get_by_path(real / name)
        assert file_row is not None and file_row.id is not None, f"{name} is not indexed"
        stored = UnitOfWork(conn).fields.get_by_file(file_row.id)
        assert stored is not None, f"{name} has no record"
        return stored.record
    finally:
        conn.close()


def _assert_truth(db: Path, real: Path, truths: dict[str, FieldTruth]) -> None:
    assert truths, "the generator gave no invoice of the chosen kind"
    for name, truth in truths.items():
        record = _stored_record(db, real, name)
        assert record.doc_type is DocumentType.INVOICE, name
        assert record.source is truth.source, name
        assert all(field.read.box is not None for field in record.fields), name
        read = {field.read.name: field.read.value for field in record.fields}
        expected = {item.name: item.value for item in truth.fields}
        for key in CHECKED[truth.source]:
            assert read.get(key) == expected.get(key), f"{name}: {key}"
        for field in record.fields:
            if field.read.level is FieldLevel.SURE:
                key = field.read.name
                assert same_value(key, expected[key], field.read.value), f"{name}: sure {key}"


def test_text_invoices_are_read_with_their_truth(tmp_path: Path) -> None:
    items = _generate(tmp_path / "generated", scans=0)
    real = tmp_path / "real"
    truths = _copy_chosen(items, real, source=RecordSource.TEXT)
    db = tmp_path / "index.db"
    index_once(db, settings_for(real))

    _field_pass(db).run()

    _assert_truth(db, real, truths)


@pytest.mark.ocr
def test_scanned_invoices_are_read_with_their_truth_after_real_ocr(tmp_path: Path) -> None:
    skip_without_tesseract()
    items = _generate(tmp_path / "generated", scans=1)
    real = tmp_path / "real"
    truths = _copy_chosen(items, real, source=RecordSource.SCAN)
    db = tmp_path / "index.db"
    settings = settings_for(real)
    index_once(db, settings)
    ocr_pass_with(db, settings, FakeClock(T0), _one_worker(db)).run()

    _field_pass(db).run()

    _assert_truth(db, real, truths)
