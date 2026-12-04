"""OCR rate and ETA of the status report, from ``ocr_jobs.done_at`` and a fake clock (M3-T11)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import FileRecord, OcrJob
from docsearch.domain.status import StatusReport
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue
from docsearch.services.status import StatusService

NOW = datetime(2026, 12, 4, 10, 0, 0, tzinfo=UTC)
OLDEST_MINUTES = 11
RATE_TOLERANCE = 1e-9


class MovingClock:
    """A clock the test sets by hand. Used as the queue clock and as the status clock."""

    def __init__(self, moment: datetime) -> None:
        self.current = moment

    def now(self) -> datetime:
        return self.current


def _seed(folder: Path, completed_minutes_ago: list[int], pending: int) -> None:
    """One scanned file with a page per completion plus ``pending`` pages.

    The completions happen at the given ages (minutes before ``NOW``), so ``done_at`` holds them.
    """
    conn = open_migrated_index(folder / "index.db")
    try:
        files = FileRepository(conn)
        root_id = files.ensure_root(Path("D:/Synthetic/Rate"))
        added = files.add(
            root_id,
            FileRecord(
                path=Path("D:/Synthetic/Rate/scan.pdf"),
                size=1,
                mtime_ns=2,
                kind=FileKind.PDF,
                state=FileState.OCR_PENDING,
            ),
        )
        assert added.id is not None
        total = len(completed_minutes_ago) + pending
        clock = MovingClock(NOW - timedelta(minutes=OLDEST_MINUTES))
        queue = OcrJobQueue(conn, clock)
        queue.enqueue(added.id, range(1, total + 1), priority=total)
        for minutes_ago in completed_minutes_ago:
            clock.current = NOW - timedelta(minutes=minutes_ago)
            queue.complete(_claim(queue, clock))
    finally:
        conn.close()


def _claim(queue: OcrJobQueue, clock: MovingClock) -> OcrJob:
    job = queue.claim("seed-worker")
    if job is None:
        raise AssertionError("a pending page was expected at minute " + str(clock.current))
    return job


def _report(folder: Path) -> StatusReport:
    service = StatusService(
        connect=lambda: open_migrated_index(folder / "index.db"),
        exists=(folder / "index.db").is_file,
        clock=MovingClock(NOW),
    )
    return service.snapshot()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "index"
    path.mkdir()
    return path


def test_rate_and_eta_use_only_the_last_five_minutes(folder: Path) -> None:
    # Completed 10, 2 and 1 minutes ago: only the last two fall inside the 5-minute window.
    _seed(folder, completed_minutes_ago=[10, 2, 1], pending=3)

    ocr = _report(folder).ocr

    assert ocr.done == 3
    assert ocr.remaining == 3
    assert ocr.pages_per_minute == pytest.approx(0.4, abs=RATE_TOLERANCE)
    assert ocr.eta_seconds == 450


def test_no_completion_in_the_window_gives_no_rate_and_no_eta(folder: Path) -> None:
    _seed(folder, completed_minutes_ago=[10], pending=2)

    ocr = _report(folder).ocr

    assert ocr.done == 1
    assert ocr.remaining == 2
    assert ocr.pages_per_minute is None
    assert ocr.eta_seconds is None


def test_nothing_remaining_gives_eta_zero(folder: Path) -> None:
    _seed(folder, completed_minutes_ago=[4, 1], pending=0)

    ocr = _report(folder).ocr

    assert ocr.remaining == 0
    assert ocr.pages_per_minute == pytest.approx(0.4, abs=RATE_TOLERANCE)
    assert ocr.eta_seconds == 0
