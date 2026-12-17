# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Pass 2 while OCR is unavailable, and after it works again (M13-T17, D-097).

The fake engine and fake pool come from the pass-2 integration support. The probe is a fake
that answers "tesseract_missing" first and "available" later. Scenario: an old install left
the pages failed with ``OcrUnavailableError``; once OCR works, the pass completes them with no
Retry click.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileState, OcrMode
from docsearch.domain.models import JobCounts
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.control import OCR_UNAVAILABLE_KEY, read_control
from docsearch.index.migrate import open_migrated_index
from docsearch.index.requeue import UNAVAILABLE_ERROR
from docsearch.jobs.queue import OcrJobQueue
from docsearch.ocr.availability import TESSERACT_MISSING
from docsearch.ocr.base import OcrSettings
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.ocr_pass import OcrPass
from docsearch.services.status import StatusService
from docsearch.text import languages
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, FakeEngine, FakeOcrPool, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    fake_pool,
    index_once,
    queue_counts_of,
    record_of,
    settings_for,
)

PAGE_ERROR = "FakePageError"
OLD_ATTEMPTS = 3


@dataclass
class Probe:
    """The availability probe: reports ``reason`` for every call until the test changes it."""

    reason: str | None
    calls: int = 0

    def __call__(self, settings: OcrSettings) -> str | None:
        self.calls += 1
        return self.reason


class Harness:
    """One index, one source folder with a two-page scanned PDF, and the pass built on them."""

    def __init__(self, root: Path, db: Path) -> None:
        self.root = root
        self.db = db
        self.clock = FakeClock(T0)
        self.engine = FakeEngine()
        self.pool: FakeOcrPool = fake_pool(db, self.engine, self.clock)
        self.probe = Probe(TESSERACT_MISSING)
        write_layout_pdf(root / DOC, [None, None])
        index_once(db, settings_for(root))

    def settings(self) -> Settings:
        return settings_for(self.root, OcrMode.INDEX_ONLY)

    def run_pass(self) -> None:
        settings = self.settings()
        packs = languages.builtin_registry().enabled(settings.languages)
        ocr = OcrPass(
            settings,
            connect=lambda: open_migrated_index(self.db),
            queue_factory=lambda conn: OcrJobQueue(conn, self.clock),
            pool_factory=lambda _ocr: self.pool,
            packs=packs,
            builder=make_page_builder(packs),
            registry=ExtractorRegistry([PdfExtractor()]),
            clock=self.clock,
            sleep=lambda _seconds: None,
            availability=self.probe,
        )
        ocr.run()

    def status_unavailable(self) -> str | None:
        status = StatusService(
            connect=lambda: open_migrated_index(self.db),
            exists=lambda: True,
            clock=self.clock,
        )
        return status.snapshot().ocr.unavailable

    def sql(self, statement: str, params: tuple[object, ...] = ()) -> list[tuple[object, ...]]:
        conn = open_migrated_index(self.db)
        try:
            return list(conn.execute(statement, params).fetchall())
        finally:
            conn.close()

    def attempts(self) -> list[int]:
        rows = self.sql("SELECT attempts FROM ocr_jobs ORDER BY page")
        return [int(str(row[0])) for row in rows]

    def mark_old_install(self, errors: dict[int, str]) -> None:
        """Make the jobs look as an old install left them: failed, attempts used up."""
        for page, error in errors.items():
            self.sql(
                "UPDATE ocr_jobs SET state = 'failed', attempts = ?, error = ? WHERE page = ?",
                (OLD_ATTEMPTS, error, page),
            )
        file_id = int(record_of(self.db, self.root / DOC).id or 0)
        self.sql("UPDATE files SET state = ? WHERE id = ?", (str(FileState.FAILED), file_id))
        self.sql(
            "INSERT INTO failures (file_id, path, reason, detail, first_seen, last_seen) "
            "VALUES (?, ?, ?, 'test', '2026-12-01T09:00:00Z', '2026-12-01T09:00:00Z')",
            (file_id, str(self.root / DOC), str(FailureReason.OCR_FAILED)),
        )

    def failure_rows(self) -> int:
        return int(str(self.sql("SELECT COUNT(*) FROM failures")[0][0]))


def _harness(tmp_path: Path) -> Harness:
    root = tmp_path / "source"
    root.mkdir()
    return Harness(root, tmp_path / "index.db")


def test_unavailable_pass_starts_no_pool_and_uses_no_attempts(tmp_path: Path) -> None:
    harness = _harness(tmp_path)

    harness.run_pass()

    assert harness.pool.starts == 0
    assert queue_counts_of(harness.db, harness.clock) == JobCounts(
        pending=2, running=0, done=0, failed=0
    )
    assert harness.attempts() == [0, 0]
    assert record_of(harness.db, harness.root / DOC).state is FileState.OCR_PENDING
    assert harness.status_unavailable() == TESSERACT_MISSING


def test_fake_engine_unavailable_then_available_completes_every_page(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    harness.run_pass()

    harness.probe.reason = None
    harness.run_pass()

    assert harness.engine.pages_called(DOC) == [1, 2]
    assert harness.pool.starts == 1
    assert queue_counts_of(harness.db, harness.clock) == JobCounts(
        pending=0, running=0, done=2, failed=0
    )
    assert record_of(harness.db, harness.root / DOC).state is FileState.COMPLETE
    assert harness.failure_rows() == 0
    assert harness.status_unavailable() is None


def test_old_install_failures_are_retried_by_the_pass_itself(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    harness.run_pass()
    harness.mark_old_install({1: UNAVAILABLE_ERROR, 2: UNAVAILABLE_ERROR})

    harness.run_pass()
    assert harness.pool.starts == 0
    assert harness.attempts() == [OLD_ATTEMPTS, OLD_ATTEMPTS], "waiting uses no attempts"

    harness.probe.reason = None
    harness.run_pass()

    assert harness.engine.pages_called(DOC) == [1, 2]
    assert queue_counts_of(harness.db, harness.clock) == JobCounts(
        pending=0, running=0, done=2, failed=0
    )
    assert record_of(harness.db, harness.root / DOC).state is FileState.COMPLETE
    assert harness.failure_rows() == 0


def test_page_with_another_error_stays_failed_after_the_pass_is_available(
    tmp_path: Path,
) -> None:
    harness = _harness(tmp_path)
    harness.run_pass()
    harness.mark_old_install({1: UNAVAILABLE_ERROR, 2: PAGE_ERROR})

    harness.probe.reason = None
    harness.run_pass()

    assert harness.engine.pages_called(DOC) == [1], "the page-specific failure is not read again"
    assert queue_counts_of(harness.db, harness.clock) == JobCounts(
        pending=0, running=0, done=1, failed=1
    )
    rows = harness.sql("SELECT state, error FROM ocr_jobs WHERE page = 2")
    assert rows == [("failed", PAGE_ERROR)]
    assert record_of(harness.db, harness.root / DOC).state is FileState.FAILED
    assert harness.failure_rows() == 1


def test_probe_result_is_stored_under_the_control_key(tmp_path: Path) -> None:
    harness = _harness(tmp_path)

    harness.run_pass()
    stored_while_missing = read_control_key(harness.db)
    harness.probe.reason = None
    harness.run_pass()

    assert stored_while_missing == TESSERACT_MISSING
    assert read_control_key(harness.db) is None


def read_control_key(db: Path) -> str | None:
    conn = open_migrated_index(db)
    try:
        return read_control(conn, OCR_UNAVAILABLE_KEY)
    finally:
        conn.close()
