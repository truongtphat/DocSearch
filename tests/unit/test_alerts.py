"""Tray alert state (M5-T09): new failures, the daemon error key and the last announced run.

Runs on a temporary ``index.db``. The paths are fictional and only their count matters.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.control import PROBLEMS_SEEN_KEY, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.alerts import AlertService, AlertState, run_key
from docsearch.services.daemon import ERROR_KEY

WHEN = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
STARTED = datetime(2026, 12, 4, 22, 0, tzinfo=UTC)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def service(db_path: Path) -> AlertService:
    return AlertService(connect=lambda: open_migrated_index(db_path), exists=db_path.is_file)


def _seed(db_path: Path, write: Callable[[IndexConnection], None]) -> None:
    conn = open_migrated_index(db_path)
    try:
        write(conn)
    finally:
        conn.close()


def _fail(conn: IndexConnection, count: int, start: int = 0) -> None:
    repo = FailureRepository(conn)
    for number in range(start, start + count):
        repo.record(Path(f"Contracts/file-{number}.pdf"), FailureReason.ENCRYPTED, WHEN)


def test_without_an_index_the_state_is_empty(tmp_path: Path) -> None:
    missing = tmp_path / "absent.db"
    service = AlertService(connect=lambda: open_migrated_index(missing), exists=missing.is_file)

    assert service.read() == AlertState()
    service.mark_problems_seen()
    service.mark_run_notified("2026-12-04T22:00:00+00:00")

    assert not missing.exists()


def test_every_failure_is_new_until_the_problem_list_is_opened(
    db_path: Path, service: AlertService
) -> None:
    _seed(db_path, lambda conn: _fail(conn, 3))

    assert service.read().new_failures == 3

    service.mark_problems_seen()
    assert service.read().new_failures == 0

    _seed(db_path, lambda conn: _fail(conn, 2, start=3))
    assert service.read().new_failures == 2


def test_a_failure_that_was_already_there_is_not_new_again(
    db_path: Path, service: AlertService
) -> None:
    _seed(db_path, lambda conn: _fail(conn, 2))
    service.mark_problems_seen()

    _seed(db_path, lambda conn: _fail(conn, 2))  # same paths again: retried, still failing

    assert service.read().new_failures == 0


def test_an_unreadable_seen_mark_counts_as_never_seen(db_path: Path, service: AlertService) -> None:
    _seed(db_path, lambda conn: _fail(conn, 4))
    _seed(db_path, lambda conn: write_control(conn, PROBLEMS_SEEN_KEY, "many"))

    assert service.read().new_failures == 4


def test_daemon_error_key_sets_the_error_flag(db_path: Path, service: AlertService) -> None:
    _seed(db_path, lambda conn: write_control(conn, ERROR_KEY, "IndexDatabaseError"))
    assert service.read().daemon_error is True

    _seed(db_path, lambda conn: write_control(conn, ERROR_KEY, ""))
    assert service.read().daemon_error is False


def test_the_announced_run_is_remembered(db_path: Path, service: AlertService) -> None:
    _seed(db_path, lambda conn: None)  # a run can only exist once the index does
    key = run_key(STARTED)
    assert service.read().notified_run is None

    service.mark_run_notified(key)

    assert service.read().notified_run == key


def test_run_key_is_the_start_time_text() -> None:
    assert run_key(STARTED) == "2026-12-04T22:00:00+00:00"
