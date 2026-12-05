# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Searchable copies end to end (M3-T09): modes, copy contents, clean-up of copies.

Pass 1 and pass 2 run for real on generated PDFs; OCR is the in-process fake engine, which
returns a generated one-page PDF as the searchable page. The original file's SHA-256 is
checked before and after every mode. The real-Tesseract copy is tested in tests/ocr.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.enums import OcrMode, RunKind
from docsearch.domain.models import FileRecord
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.ocr.base import OcrSettings
from docsearch.ocr.searchable_copy import CopyError
from docsearch.services.copies import CopyService
from docsearch.services.copy_store import CopyStore
from docsearch.services.indexing import IndexingService
from tests.integration.indexing_support import T0, Clock, record_id
from tests.integration.ocr_support import FakeClock, FakeEngine, FakeOcrPool, write_layout_pdf
from tests.integration.pass_two_support import fake_pool, ocr_pass_with, record_of, settings_for

SOURCE = "scan.pdf"
TEXT_PAGE = "Clause text page"
SCANNED_MARKER = "scanned sheet 2 marker scan"


class Setup:
    """One index, one document folder, one copy store and the services over them."""

    def __init__(self, tmp_path: Path, mode: OcrMode) -> None:
        self.root = tmp_path / "docs"
        self.db = tmp_path / "index.db"
        self.data = tmp_path / "data"
        self.store = CopyStore(lambda: self.data)
        self.clock = FakeClock(T0)
        self.engine = FakeEngine(with_pdf=True)
        self.pool: FakeOcrPool = fake_pool(self.db, self.engine, self.clock)
        self.settings = settings_for(self.root, mode)
        self.ocr = ocr_pass_with(self.db, self.settings, self.clock, self._pool_for, self.store)
        self.copies = CopyService(
            store=self.store,
            ocr=self.ocr,
            connect=lambda: open_migrated_index(self.db),
        )
        self.indexing = IndexingService(
            self.settings,
            connect=lambda: open_migrated_index(self.db),
            registry=ExtractorRegistry([PdfExtractor()]),
            clock=Clock(T0),
            ocr=self.ocr,
            copies=self.copies,
        )

    @property
    def source(self) -> Path:
        return self.root / SOURCE

    def write_source(self, layout: list[str | None]) -> None:
        write_layout_pdf(self.source, layout)

    def record(self) -> FileRecord:
        return record_of(self.db, self.source)

    def copy_of_record(self) -> Path:
        record = self.record()
        assert record.hash is not None
        return self.store.copy_path(record.hash)

    def _pool_for(self, ocr: OcrSettings) -> FakeOcrPool:
        """The fake pool; it records the OcrSettings the pass hands it."""
        self.pool.ocr_settings = ocr
        return self.pool


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def page_texts(path: Path) -> list[str]:
    doc = pymupdf.open(str(path))
    try:
        return [page.get_text() for page in doc]
    finally:
        doc.close()


@pytest.mark.parametrize("mode", [OcrMode.INDEX_ONLY, OcrMode.INDEX_AND_COPY, OcrMode.ON_DEMAND])
def test_every_mode_leaves_the_original_unchanged(tmp_path: Path, mode: OcrMode) -> None:
    setup = Setup(tmp_path, mode)
    setup.write_source([TEXT_PAGE, None])
    before = sha256(setup.source)

    setup.indexing.run(RunKind.MANUAL)
    if mode is OcrMode.ON_DEMAND:
        setup.copies.ensure_copy(record_id(setup.record()))

    assert sha256(setup.source) == before


def test_index_and_copy_builds_a_searchable_copy(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.INDEX_AND_COPY)
    setup.write_source([TEXT_PAGE, None])
    original_texts = page_texts(setup.source)

    setup.indexing.run(RunKind.MANUAL)

    copy = setup.copy_of_record()
    assert copy.is_file()
    texts = page_texts(copy)
    assert texts[0] == original_texts[0]
    assert SCANNED_MARKER in texts[1]


def test_index_only_makes_no_copies_folder(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.INDEX_ONLY)
    setup.write_source([TEXT_PAGE, None])

    setup.indexing.run(RunKind.MANUAL)

    assert not setup.store.folder.exists()


def test_on_demand_runs_no_ocr_until_a_copy_is_asked_for(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.ON_DEMAND)
    setup.write_source([TEXT_PAGE, None])

    setup.indexing.run(RunKind.MANUAL)
    assert setup.engine.calls == []
    assert not setup.copy_of_record().exists()

    copy = setup.copies.ensure_copy(record_id(setup.record()))

    assert copy == setup.copy_of_record()
    assert setup.engine.pages_called(SOURCE) == [2]
    assert SCANNED_MARKER in page_texts(copy)[1]


def test_copy_is_deleted_when_the_source_is_deleted(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.INDEX_AND_COPY)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)
    copy = setup.copy_of_record()
    assert copy.is_file()

    setup.source.unlink()
    setup.indexing.run(RunKind.MANUAL)

    assert not copy.exists()


def test_copy_is_dropped_when_the_source_changes(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.INDEX_AND_COPY)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)
    old_copy = setup.copy_of_record()
    setup.write_source(["changed text", None])

    setup.indexing.run(RunKind.MANUAL)

    assert not old_copy.exists()
    assert setup.copy_of_record().is_file()
    assert setup.copy_of_record() != old_copy


def test_prune_orphans_removes_only_copies_without_a_file(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.INDEX_AND_COPY)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)
    live = setup.copy_of_record()
    orphan = setup.store.copy_path("ff" * 32)
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(b"left over")

    removed = setup.copies.prune_orphans()

    assert removed == 1
    assert not orphan.exists()
    assert live.is_file()


def test_failed_assembly_leaves_no_copy_and_no_tmp_file(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.ON_DEMAND)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)
    record = setup.record()
    assert record.id is not None and record.hash is not None
    setup.store.stage_page(record.id, 2, b"this is not a PDF")

    with pytest.raises(CopyError):
        setup.store.assemble(record)

    assert not setup.copy_of_record().exists()
    assert not setup.copy_of_record().with_suffix(".tmp").exists()


def test_ensure_copy_raises_when_the_copy_was_not_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pass 2 only logs a failed assembly; the action must not report a copy that is not there.
    setup = Setup(tmp_path, OcrMode.ON_DEMAND)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)

    def fail(record: FileRecord) -> None:
        raise CopyError("assembly failed", path=record.path)

    monkeypatch.setattr(setup.store, "assemble", fail)

    with pytest.raises(CopyError):
        setup.copies.ensure_copy(record_id(setup.record()))

    assert not setup.copy_of_record().exists()


def test_ensure_copy_of_an_unknown_file_raises(tmp_path: Path) -> None:
    setup = Setup(tmp_path, OcrMode.ON_DEMAND)
    setup.write_source([TEXT_PAGE, None])
    setup.indexing.run(RunKind.MANUAL)

    with pytest.raises(CopyError):
        setup.copies.ensure_copy(999_999)
