"""Composition root: builds the services that interfaces use, from ``Settings``.

Later tasks add services as fields and construct them in :func:`build_container`. Interfaces
receive a ``Container`` and never construct infrastructure themselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from docsearch.archives import builtin_archive_readers
from docsearch.common.paths import LOGS_DIR_NAME, app_data_dir, db_path
from docsearch.config.settings import Settings
from docsearch.extractors import builtin_previewers
from docsearch.extractors.preview_pdf import PdfPagePreviewer
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices.reader import InvoiceReader
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.availability import unavailable_reason
from docsearch.ocr.base import OcrSettings, default_tessdata_dir, language_string
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.platform.opener import default_opener
from docsearch.platform.word_com import WordConverter
from docsearch.scanning.walker import Walker
from docsearch.services.archives import ArchiveService
from docsearch.services.contracts import ContractService
from docsearch.services.copies import CopyService
from docsearch.services.copy_store import CopyStore
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.field_pass import FieldPass, stop_or_paused
from docsearch.services.field_words import FieldWords
from docsearch.services.folder_removal import FolderRemovalService
from docsearch.services.indexing import IndexingService, open_default_index, utc_now
from docsearch.services.indexing_invoices import full_registry
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.invoice_links import InvoiceLinker
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.invoices import InvoiceService
from docsearch.services.log_bundle import LogBundleService
from docsearch.services.logs import LogService
from docsearch.services.ocr_pass import OcrPass
from docsearch.services.opening import OpenService
from docsearch.services.passage import PassageService
from docsearch.services.preview import PreviewService
from docsearch.services.preview_boxes import PageBoxes
from docsearch.services.preview_cache import CACHE_FOLDER, PreviewCache
from docsearch.services.preview_layout import WordLayout
from docsearch.services.privacy import secure_data_dir
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService, default_index_exists
from docsearch.services.survey import SurveyService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer


@dataclass(frozen=True, slots=True)
class Container:
    """Everything a command needs. Frozen: build a new container instead of mutating one."""

    settings: Settings
    survey: SurveyService
    indexing: IndexingService
    folder_removal: FolderRemovalService
    search: SearchService
    opening: OpenService
    copies: CopyService
    status: StatusService
    fields: FieldPass
    preview: PreviewService
    passages: PassageService
    archives: ArchiveService
    invoices: InvoiceService
    invoice_list: InvoiceListService
    contracts: ContractService
    field_answers: FieldAnswerService
    logs: LogService
    log_bundle: LogBundleService


def build_ocr_pass(settings: Settings, copies: CopyStore | None = None) -> OcrPass:
    """Pass 2 wired to the real index, the Tesseract worker pool and the enabled languages.

    The pool gets the OCR settings built by ``OcrPass`` (DPI and languages from ``settings``).
    The tessdata folder is left to TESSDATA_PREFIX (see the M6 installer). ``copies`` receives
    the searchable-copy material (M3-T09); without it no copy is made.
    """
    packs = languages.builtin_registry().enabled(settings.languages)
    return OcrPass(
        settings,
        connect=open_default_index,
        queue_factory=lambda conn: OcrJobQueue(conn, SystemClock()),
        pool_factory=lambda ocr: OcrWorkerPool(
            db_path(), TesseractEngine.name, ocr, workers=settings.workers
        ),
        packs=packs,
        builder=make_page_builder(packs),
        registry=full_registry(),
        clock=utc_now,
        copies=copies,
        availability=unavailable_reason,
    )


def build_container(settings: Settings) -> Container:
    """Create the container for the given settings.

    The only I/O is restricting the app data folder to the current user (M6-T08); the index
    opens per run.
    """
    secure_data_dir(app_data_dir())
    survey = SurveyService(settings, Walker.from_settings(settings))
    store = CopyStore(app_data_dir)
    ocr = build_ocr_pass(settings, store)
    copies = CopyService(store=store, ocr=ocr, connect=open_default_index)
    removal = FolderRemovalService(
        connect=open_default_index,
        index_exists=default_index_exists,
        clock=utc_now,
        copies=copies,
        preview=preview_cache(),
    )
    indexing = IndexingService(
        settings, ocr=ocr, copies=copies, preview=preview_cache(), removal=removal
    )
    search = SearchService(settings)
    opening = OpenService(opener=default_opener())
    parts = preview_parts(settings)
    preview = build_preview_service(settings, parts)
    fields = build_field_pass(parts)
    return Container(
        settings=settings,
        survey=survey,
        indexing=indexing,
        folder_removal=removal,
        search=search,
        opening=opening,
        copies=copies,
        status=StatusService(readers=fields.readers),
        fields=fields,
        preview=preview,
        passages=build_passage_service(parts),
        archives=ArchiveService(
            settings,
            registry=builtin_archive_readers(),
            connect=open_default_index,
            clock=utc_now,
        ),
        invoices=InvoiceService(
            open_default_index, today=date.today, index_exists=default_index_exists
        ),
        contracts=ContractService(open_default_index, index_exists=default_index_exists),
        invoice_list=InvoiceListService(
            open_default_index, today=date.today, index_exists=default_index_exists
        ),
        field_answers=FieldAnswerService(
            open_default_index, index_exists=default_index_exists, now=utc_now
        ),
        # The folder path only: the log folder is created by the logging setup, not here.
        logs=LogService(app_data_dir() / LOGS_DIR_NAME),
        # Reads the same folder only; nothing is created here (M13-T23).
        log_bundle=LogBundleService(app_data_dir() / LOGS_DIR_NAME),
    )


def build_field_pass(parts: PreviewParts) -> FieldPass:
    """Pass 3 (M15-T07) with its readers, on the real index (M15-T27 wires the invoice reader).

    The stop test is the daemon's stop request or OCR paused, so the pass leaves the PC alone
    exactly when OCR does. The word boxes come from a box cache of its own (same engine and OCR
    settings as the preview), because the pass and the preview run in different threads.
    """
    words = FieldWords(PdfPagePreviewer(), PageBoxes(TesseractEngine(), parts.ocr_settings))
    links = InvoiceLinker(parts.normalizer.normalize_for_search)
    return FieldPass(
        open_default_index,
        DocumentReaderRegistry((ContractReader(), InvoiceReader())),
        should_stop=stop_or_paused(open_default_index),
        links=links,
        words=words,
    )


def preview_cache() -> PreviewCache:
    """The Word PDF renderings of the original-layout preview, in the data folder (M8-T13)."""
    return PreviewCache(app_data_dir() / CACHE_FOLDER)


@dataclass(frozen=True, slots=True)
class PreviewParts:
    """What the page previews share: one normaliser, OCR settings, OCR box cache and layout."""

    normalizer: Normalizer
    ocr_settings: OcrSettings
    boxes: PageBoxes
    word_layout: WordLayout


def preview_parts(settings: Settings) -> PreviewParts:
    """The parts of the page previews, wired to the enabled languages (M5-T04, M15-T24).

    Scanned pages are OCR'd on demand with the same Tesseract engine and DPI as pass 2.
    """
    packs = languages.builtin_registry().enabled(settings.languages)
    ocr_settings = OcrSettings(
        languages=language_string(packs),
        dpi=settings.ocr_dpi,
        tessdata_dir=default_tessdata_dir(settings.tessdata_model),
    )
    return PreviewParts(
        normalizer=Normalizer(packs),
        ocr_settings=ocr_settings,
        boxes=PageBoxes(TesseractEngine(), ocr_settings),
        word_layout=WordLayout(preview_cache(), WordConverter()),
    )


def build_preview_service(settings: Settings, parts: PreviewParts | None = None) -> PreviewService:
    """The page preview wired to the index and the enabled languages (M5-T04).

    ``parts`` is shared with the passage service when given; otherwise it is made here.
    """
    shared = preview_parts(settings) if parts is None else parts
    return PreviewService(
        extractors=full_registry(),
        previewers=builtin_previewers(),
        normalizer=shared.normalizer,
        ocr_settings=shared.ocr_settings,
        boxes=shared.boxes,
        word_layout=shared.word_layout,
    )


def build_passage_service(parts: PreviewParts) -> PassageService:
    """The passage of a read field on its page (M15-T24), sharing the page preview's parts."""
    return PassageService(
        extractors=full_registry(),
        previewers=builtin_previewers(),
        normalizer=parts.normalizer,
        boxes=parts.boxes,
        word_layout=parts.word_layout,
    )
