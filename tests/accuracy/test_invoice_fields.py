"""Accuracy of the invoice reader on the synthetic tuning invoices (M15-T13).

The tuning invoice set is generated: a text PDF and a scan of every tuning family, and the
look-alikes. Each document is read as the product reads it. The pages the reader reads (the first
two and the last of at most ``MAX_PAGES``) get their word boxes from the text layer (text PDF) or
from the Tesseract engine (scan: ``ocr_page`` for the text, ``ocr_words`` for the boxes). Scans are
read in at most ``SCAN_WORKERS`` worker processes. The registry claims and reads every document
once, and ``field_eval`` scores the result. Only the tuning group is asserted: text precision at
least 0.99 and recall at least 0.97 over all fields together; sure precision on scans at least 0.98
and recall at least 0.90; document type precision at least 0.98; every tuning invoice recognised
and no look-alike read. The figures per field go to a report in a temporary folder.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from typing import Final

import pytest

from docsearch.accuracy.field_eval import ExpectedDocument, FieldEvaluation, FieldRow, evaluate
from docsearch.accuracy.field_report import write_field_report
from docsearch.domain.document_fields import DocumentRecord, DocumentType, RecordSource
from docsearch.domain.preview import WordBox
from docsearch.extractors.pdf import PdfExtractor
from docsearch.extractors.preview_pdf import PdfPagePreviewer
from docsearch.fields.base import (
    DocumentReaderRegistry,
    DocumentText,
    PageText,
    PageWords,
    WordSource,
    reader_pages,
)
from docsearch.fields.invoices import InvoiceReader
from docsearch.ocr.base import DEFAULT_DPI, DEFAULT_LANGUAGES, OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.field_pass import MAX_PAGES
from docsearch.text.normalize import to_nfc
from docsearch_testkit.field_truth import Split, iter_fields
from docsearch_testkit.invoice_gen import ALL_INVOICE_FAMILIES, NOT_COUNTED, generate_invoices
from docsearch_testkit.invoice_look_alikes import TUNING_INVOICE_LOOK_ALIKES
from docsearch_testkit.invoice_real_families import REAL_LOOK_ALIKES
from tests.accuracy.field_support import to_expected

SEED: Final = 19
PER_FAMILY: Final = 3
SCAN_WORKERS: Final = 4
TEXT_PRECISION: Final = 0.99
TEXT_RECALL: Final = 0.97
SCAN_SURE_PRECISION: Final = 0.98
SCAN_RECALL: Final = 0.90
TYPE_PRECISION: Final = 0.98
TUNING: Final = Split.TUNING.value
PREVIEW_WIDTH_PX: Final = 50  # only the page size and the text-layer words are used
# Every counted tuning family (M15-T30: all of them, the older and the realistic ones alike).
LOOK_ALIKE_FAMILIES: Final = tuple(
    family.name
    for family in (*ALL_INVOICE_FAMILIES, *TUNING_INVOICE_LOOK_ALIKES, *REAL_LOOK_ALIKES)
    if family.split is Split.TUNING
    and (family.doc_type is None or family.name.startswith(("look_", "real_look_")))
    and family.name not in NOT_COUNTED
)
INVOICE_FAMILIES: Final = tuple(
    family.name
    for family in ALL_INVOICE_FAMILIES
    if family.split is Split.TUNING
    and family.doc_type is not None
    and family.name not in NOT_COUNTED
)


@dataclass(frozen=True, slots=True)
class PageData:
    """One page the reader reads: its text, its word boxes and its size in points."""

    number: int
    text: str
    words: tuple[WordBox, ...]
    width_pt: float
    height_pt: float


@dataclass(frozen=True, slots=True)
class ScanJob:
    """One document to read: its file, its source and the number of pages the reader sees."""

    path: Path
    source: RecordSource
    page_count: int

    @property
    def reader_numbers(self) -> tuple[int, ...]:
        """The page numbers that get word boxes (see ``reader_pages``)."""
        pages = tuple(PageText(number=n, text="") for n in range(1, self.page_count + 1))
        return reader_pages(DocumentText(source=self.source, pages=pages))


@dataclass(frozen=True, slots=True)
class Read:
    """A tuning document read once: its family, its truth, its page data and the record."""

    family: str
    expected: ExpectedDocument
    job: ScanJob
    pages: tuple[PageData, ...]
    record: DocumentRecord | None


def _page_count(path: Path) -> int:
    """The pages the field pass would read of ``path``: at most ``MAX_PAGES``."""
    return sum(1 for _ in islice(PdfExtractor().iter_pages(path), MAX_PAGES))


def _text_layer(path: Path, numbers: tuple[int, ...]) -> dict[int, str]:
    """The text layer of the pages ``numbers`` of a text PDF."""
    pages = islice(PdfExtractor().iter_pages(path), max(numbers))
    return {page.number: to_nfc(page.text or "") for page in pages if page.number in numbers}


def _scan_page(path: Path, number: int) -> PageData:
    """OCR of one scanned page: text through ``ocr_page``, word boxes through ``ocr_words``."""
    engine = TesseractEngine()
    settings = OcrSettings(languages=DEFAULT_LANGUAGES, dpi=DEFAULT_DPI)
    text = engine.ocr_page(path, number, settings).text
    words = engine.ocr_words(path, number, settings)
    preview = PdfPagePreviewer().render(path, number, PREVIEW_WIDTH_PX)
    return PageData(number, to_nfc(text), words, preview.width_pt, preview.height_pt)


def read_pages(job: ScanJob) -> tuple[PageData, ...]:
    """The page data the reader needs of one document (module level: it runs in a worker)."""
    if job.source is RecordSource.SCAN:
        return tuple(_scan_page(job.path, number) for number in job.reader_numbers)
    texts = _text_layer(job.path, job.reader_numbers)
    out: list[PageData] = []
    for number in job.reader_numbers:
        preview = PdfPagePreviewer().render(job.path, number, PREVIEW_WIDTH_PX)
        out.append(
            PageData(
                number, texts.get(number, ""), preview.words, preview.width_pt, preview.height_pt
            )
        )
    return tuple(out)


def _document(job: ScanJob, pages: tuple[PageData, ...]) -> DocumentText:
    """The document the registry sees: every page number, text only where it was read."""
    texts = {item.number: item.text for item in pages}
    numbered = tuple(
        PageText(number=number, text=texts.get(number, ""))
        for number in range(1, job.page_count + 1)
    )
    return DocumentText(source=job.source, pages=numbered)


def _word_source(pages: tuple[PageData, ...]) -> WordSource:
    """A word source that gives the boxes read before, for the page numbers asked."""
    by_number = {item.number: item for item in pages}

    def source(numbers: tuple[int, ...]) -> tuple[PageWords, ...]:
        return tuple(
            PageWords(
                number=number,
                words=by_number[number].words,
                width_pt=by_number[number].width_pt,
                height_pt=by_number[number].height_pt,
            )
            for number in numbers
        )

    return source


def _read_all(jobs: list[ScanJob]) -> list[tuple[PageData, ...]]:
    """The page data of every job: scans in worker processes, text PDFs in this process."""
    scans = [job for job in jobs if job.source is RecordSource.SCAN]
    done: dict[Path, tuple[PageData, ...]] = {}
    with ProcessPoolExecutor(max_workers=SCAN_WORKERS) as pool:
        for job, pages in zip(scans, pool.map(read_pages, scans), strict=True):
            done[job.path] = pages
    for job in jobs:
        if job.source is not RecordSource.SCAN:
            done[job.path] = read_pages(job)
    return [done[job.path] for job in jobs]


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("invoice_set")
    generate_invoices(
        root,
        seed=SEED,
        per_family=PER_FAMILY,
        scans_per_family=1,
        splits=(Split.TUNING,),
    )
    return root


@pytest.fixture(scope="module")
def reads(generated: Path) -> tuple[Read, ...]:
    """Every tuning document read once by the registry (scans OCR'd in worker processes)."""
    entries = [
        (truth.family, to_expected(truth), ScanJob(path, truth.source, _page_count(path)))
        for path, truth in iter_fields(generated / TUNING)
        if truth.family not in NOT_COUNTED
    ]
    pages_of = _read_all([job for _family, _expected, job in entries])
    registry = DocumentReaderRegistry((InvoiceReader(),))
    out: list[Read] = []
    for (family, expected, job), pages in zip(entries, pages_of, strict=True):
        record = registry.read_document(_document(job, pages), _word_source(pages))
        out.append(Read(family, expected, job, pages, record))
    return tuple(out)


@pytest.fixture(scope="module")
def evaluation(reads: tuple[Read, ...]) -> FieldEvaluation:
    return evaluate((item.expected, item.record) for item in reads)


def _total(evaluation: FieldEvaluation, source: RecordSource) -> FieldRow:
    rows = [row for row in evaluation.totals if row.group == TUNING and row.source is source]
    assert len(rows) == 1, f"no tuning total for {source.value}"
    return rows[0]


def test_tuning_text_invoices_meet_the_gate(evaluation: FieldEvaluation) -> None:
    total = _total(evaluation, RecordSource.TEXT)
    assert total.precision is not None and total.precision >= TEXT_PRECISION
    assert total.recall is not None and total.recall >= TEXT_RECALL


def test_tuning_scans_meet_the_gate(evaluation: FieldEvaluation) -> None:
    total = _total(evaluation, RecordSource.SCAN)
    assert total.sure_precision is not None and total.sure_precision >= SCAN_SURE_PRECISION
    assert total.recall is not None and total.recall >= SCAN_RECALL


def test_tuning_document_types_meet_the_gate(evaluation: FieldEvaluation) -> None:
    rows = [row for row in evaluation.types if row.group == TUNING]
    assert rows, "no tuning document types scored"
    low = [
        f"{row.source.value} {row.doc_type.value} precision {row.precision}"
        for row in rows
        if row.precision is None or row.precision < TYPE_PRECISION
    ]
    assert low == []


@pytest.mark.parametrize("family", INVOICE_FAMILIES)
def test_tuning_invoice_family_is_recognised(reads: tuple[Read, ...], family: str) -> None:
    members = [item for item in reads if item.family == family]
    assert members, f"no tuning documents for {family}"
    for item in members:
        assert item.record is not None, item.job.path.name
        assert item.record.doc_type is DocumentType.INVOICE, item.job.path.name


@pytest.mark.parametrize("family", LOOK_ALIKE_FAMILIES)
def test_look_alike_family_is_not_read_as_invoice(reads: tuple[Read, ...], family: str) -> None:
    members = [item for item in reads if item.family == family]
    assert members, f"no tuning documents for {family}"
    assert all(item.record is None for item in members), family


def test_report_is_written_to_a_temporary_folder(
    evaluation: FieldEvaluation, tmp_path: Path
) -> None:
    target = tmp_path / "invoice_fields.md"
    write_field_report(target, evaluation, title="Invoice reader, synthetic tuning set")
    assert "## Document types" in target.read_text(encoding="utf-8")
    assert target.with_suffix(".json").exists()
