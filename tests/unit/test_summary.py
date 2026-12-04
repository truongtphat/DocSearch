"""Morning summary (M5-T09): the nightly runs since the last dismissal, on a temporary index.

The clock is fake, so the times are exact. Only the counts and the run kinds matter here; no
path or document text is involved.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.bookkeeping import RunRepository
from docsearch.index.control import SUMMARY_SEEN_KEY, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.summary import MorningSummary, MorningSummaryService, summarise

NIGHT = datetime(2026, 12, 3, 22, 0, tzinfo=UTC)
DAY = timedelta(days=1)
NEXT_NIGHT = datetime(2026, 12, 6, 22, 0, tzinfo=UTC)  # after the dismissal below


def _run(
    conn: IndexConnection,
    kind: RunKind,
    started: datetime,
    *,
    new: int = 0,
    changed: int = 0,
    deleted: int = 0,
    failed: int = 0,
    finished: bool = True,
) -> None:
    repo = RunRepository(conn)
    run_id = repo.start(kind, started)
    if finished:
        repo.finish(
            run_id,
            RunSummary(
                kind=kind,
                started=started,
                finished=started + timedelta(hours=1),
                new=new,
                changed=changed,
                deleted=deleted,
                failed=failed,
            ),
        )


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock_now() -> list[datetime]:
    return [datetime(2026, 12, 5, 8, 0, tzinfo=UTC)]


@pytest.fixture
def service(db_path: Path, clock_now: list[datetime]) -> MorningSummaryService:
    return MorningSummaryService(
        connect=lambda: open_migrated_index(db_path),
        exists=db_path.is_file,
        clock=lambda: clock_now[0],
    )


def _seed(db_path: Path, write: Callable[[IndexConnection], None]) -> None:
    conn = open_migrated_index(db_path)
    try:
        write(conn)
    finally:
        conn.close()


def test_summarise_gives_none_when_no_file_changed() -> None:
    quiet = RunSummary(kind=RunKind.NIGHTLY, started=NIGHT, finished=NIGHT)

    assert summarise([]) is None
    assert summarise([quiet]) is None


def test_summarise_adds_the_counts_of_every_run() -> None:
    runs = [
        RunSummary(kind=RunKind.NIGHTLY, started=NIGHT, new=20, changed=1, deleted=0, failed=1),
        RunSummary(kind=RunKind.NIGHTLY, started=NIGHT + DAY, new=5, changed=2, deleted=2),
    ]

    assert summarise(runs) == MorningSummary(runs=2, new=25, changed=3, deleted=2, failed=1)


def test_no_summary_when_there_are_no_runs(service: MorningSummaryService) -> None:
    assert service.pending() is None
    assert service.summary_since(None) is None


def test_before_any_dismissal_only_the_newest_nightly_run_counts(
    db_path: Path, service: MorningSummaryService
) -> None:
    def write(conn: IndexConnection) -> None:
        _run(conn, RunKind.NIGHTLY, NIGHT - DAY, new=100)
        _run(conn, RunKind.NIGHTLY, NIGHT, new=25, changed=3, deleted=2, failed=1)

    _seed(db_path, write)

    assert service.pending() == MorningSummary(runs=1, new=25, changed=3, deleted=2, failed=1)


def test_only_nightly_runs_are_summarised(db_path: Path, service: MorningSummaryService) -> None:
    def write(conn: IndexConnection) -> None:
        _run(conn, RunKind.MANUAL, NIGHT, new=40)
        _run(conn, RunKind.WATCH, NIGHT + DAY, changed=9)

    _seed(db_path, write)

    assert service.pending() is None


def test_an_unfinished_nightly_run_is_not_summarised(
    db_path: Path, service: MorningSummaryService
) -> None:
    _seed(db_path, lambda conn: _run(conn, RunKind.NIGHTLY, NIGHT, new=9, finished=False))

    assert service.pending() is None


def test_a_dismissed_summary_is_shown_once_and_the_next_starts_from_there(
    db_path: Path, service: MorningSummaryService, clock_now: list[datetime]
) -> None:
    _seed(db_path, lambda conn: _run(conn, RunKind.NIGHTLY, NIGHT, new=25))
    assert service.pending() is not None

    service.mark_seen()
    assert service.last_seen() == clock_now[0]
    assert service.pending() is None

    _seed(db_path, lambda conn: _run(conn, RunKind.NIGHTLY, NEXT_NIGHT, changed=3, deleted=2))
    assert service.pending() == MorningSummary(runs=1, new=0, changed=3, deleted=2, failed=0)


def test_runs_before_the_dismissal_are_not_counted_again(
    db_path: Path, service: MorningSummaryService
) -> None:
    def write(conn: IndexConnection) -> None:
        _run(conn, RunKind.NIGHTLY, NIGHT, new=25)
        _run(conn, RunKind.NIGHTLY, NIGHT + DAY, new=4)

    _seed(db_path, write)

    assert service.summary_since(NIGHT + timedelta(hours=1)) == MorningSummary(
        runs=1, new=4, changed=0, deleted=0, failed=0
    )


def test_an_unreadable_seen_time_counts_as_never_dismissed(
    db_path: Path, service: MorningSummaryService
) -> None:
    def write(conn: IndexConnection) -> None:
        _run(conn, RunKind.NIGHTLY, NIGHT, new=25)
        write_control(conn, SUMMARY_SEEN_KEY, "not a time")

    _seed(db_path, write)

    assert service.last_seen() is None
    assert service.pending() == MorningSummary(runs=1, new=25, changed=0, deleted=0, failed=0)


def test_without_an_index_nothing_is_shown_and_no_file_is_created(tmp_path: Path) -> None:
    missing = tmp_path / "absent" / "index.db"
    service = MorningSummaryService(
        connect=lambda: open_migrated_index(missing), exists=missing.is_file
    )

    assert service.pending() is None
    service.mark_seen()

    assert not missing.exists()
