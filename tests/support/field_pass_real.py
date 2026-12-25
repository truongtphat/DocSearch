"""The real field pass and its OCR pool, for the tests on generated documents (M15-T27, M15-T14)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.extractors.preview_pdf import PdfPagePreviewer
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices import InvoiceReader
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.base import OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.field_pass import FieldPass
from docsearch.services.field_words import FieldWords
from docsearch.services.preview_boxes import PageBoxes


def one_worker(db: Path) -> Callable[[OcrSettings], OcrWorkerPool]:
    """The OCR pool of the real pass: one Tesseract worker."""

    def make(ocr: OcrSettings) -> OcrWorkerPool:
        return OcrWorkerPool(db, TesseractEngine.name, ocr, workers=1)

    return make


def real_field_pass(db: Path) -> FieldPass:
    """The field pass with the real readers, PDF previewer and word boxes."""
    words = FieldWords(PdfPagePreviewer(), PageBoxes(TesseractEngine(), OcrSettings()))
    registry = DocumentReaderRegistry((ContractReader(), InvoiceReader()))
    return FieldPass(lambda: open_migrated_index(db), registry, words=words)
