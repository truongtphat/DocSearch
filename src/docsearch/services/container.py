"""Composition root: builds the services that interfaces use, from ``Settings``.

Later tasks add services as fields and construct them in :func:`build_container`. Interfaces
receive a ``Container`` and never construct infrastructure themselves.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.common.paths import db_path
from docsearch.config.settings import Settings
from docsearch.extractors import builtin_registry
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.platform.opener import default_opener
from docsearch.scanning.walker import Walker
from docsearch.services.indexing import IndexingService, open_default_index, utc_now
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.ocr_pass import OcrPass
from docsearch.services.opening import OpenService
from docsearch.services.search import SearchService
from docsearch.services.survey import SurveyService
from docsearch.text import languages


@dataclass(frozen=True, slots=True)
class Container:
    """Everything a command needs. Frozen: build a new container instead of mutating one."""

    settings: Settings
    survey: SurveyService
    indexing: IndexingService
    search: SearchService
    opening: OpenService


def build_ocr_pass(settings: Settings) -> OcrPass:
    """Pass 2 wired to the real index, the Tesseract worker pool and the enabled languages.

    The pool gets the OCR settings built by ``OcrPass`` (DPI and languages from ``settings``).
    The tessdata folder is left to TESSDATA_PREFIX (see the M6 installer).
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
        registry=builtin_registry(),
        clock=utc_now,
    )


def build_container(settings: Settings) -> Container:
    """Create the container for the given settings. Does no I/O (the index opens per run)."""
    survey = SurveyService(settings, Walker.from_settings(settings))
    indexing = IndexingService(settings, ocr=build_ocr_pass(settings))
    search = SearchService(settings)
    opening = OpenService(opener=default_opener())
    return Container(
        settings=settings,
        survey=survey,
        indexing=indexing,
        search=search,
        opening=opening,
    )
