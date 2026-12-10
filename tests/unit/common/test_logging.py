"""Tests for privacy-safe logging: daily files, size cap, clean-up, error hooks (M10-T07)."""

from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from docsearch.common.logging import (
    OLD_LOG_FILE_NAME,
    TEXT_FLAG,
    DailyFileHandler,
    NoDocumentTextFilter,
    close_logging,
    log_file_name,
    log_uncaught_errors,
    prune_logs,
    setup_logging,
)


@pytest.fixture
def logger_cleanup() -> Iterator[None]:
    yield
    logger = logging.getLogger("docsearch")
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


def test_text_flag_dropped(tmp_path: Path, logger_cleanup: None) -> None:
    logger = setup_logging(tmp_path)
    logger.info("secret-sentence-xyz", extra={TEXT_FLAG: True})
    logger.info("ordinary-line-abc")
    for handler in logger.handlers:
        handler.flush()
    content = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert "secret-sentence-xyz" not in content
    assert "ordinary-line-abc" in content


def test_normal_record_written(tmp_path: Path, logger_cleanup: None) -> None:
    logger = setup_logging(tmp_path)
    logger.warning("indexed path=%s", "folder/file.pdf")
    for handler in logger.handlers:
        handler.flush()
    content = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert "WARNING docsearch: indexed path=folder/file.pdf" in content


def test_setup_idempotent(tmp_path: Path, logger_cleanup: None) -> None:
    setup_logging(tmp_path)
    logger = setup_logging(tmp_path)
    assert len(logger.handlers) == 1


def test_filter_rejects_flagged_record() -> None:
    flagged = logging.LogRecord("docsearch", logging.INFO, __file__, 1, "x", None, None)
    setattr(flagged, TEXT_FLAG, True)
    plain = logging.LogRecord("docsearch", logging.INFO, __file__, 1, "y", None, None)
    filt = NoDocumentTextFilter()
    assert filt.filter(flagged) is False
    assert filt.filter(plain) is True


def test_setup_for_another_folder_moves_the_one_file_handler(
    tmp_path: Path, logger_cleanup: None
) -> None:
    setup_logging(tmp_path / "first")
    logger = setup_logging(tmp_path / "second")

    folders = [h.folder for h in logger.handlers if isinstance(h, DailyFileHandler)]
    assert folders == [tmp_path / "second"]
    assert len(logger.handlers) == 1


def test_unwritable_log_folder_is_not_an_error(tmp_path: Path, logger_cleanup: None) -> None:
    blocker = tmp_path / "a-file"
    blocker.write_bytes(b"")

    logger = setup_logging(blocker / "logs")

    assert logger.handlers == []


def test_lines_carry_the_process_id(tmp_path: Path, logger_cleanup: None) -> None:
    logger = setup_logging(tmp_path)
    logger.info("hello")
    close_logging()

    content = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert f"[{os.getpid()}] INFO docsearch: hello" in content


def test_uncaught_error_is_logged_with_its_traceback_then_passed_on(
    tmp_path: Path, logger_cleanup: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[type[BaseException]] = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, _error, _trace: seen.append(kind))
    setup_logging(tmp_path)
    log_uncaught_errors()

    try:
        raise ValueError("boom-xyz")
    except ValueError as exc:
        sys.excepthook(type(exc), exc, exc.__traceback__)
    close_logging()

    content = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert "CRITICAL docsearch: unexpected error" in content
    assert "Traceback" in content and "boom-xyz" in content
    assert seen == [ValueError]


def test_uncaught_thread_error_is_logged(
    tmp_path: Path, logger_cleanup: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(threading, "excepthook", lambda _args: None)
    setup_logging(tmp_path)
    log_uncaught_errors()

    def fail() -> None:
        raise RuntimeError("thread-boom")

    worker = threading.Thread(target=fail, name="worker-x")
    worker.start()
    worker.join()
    close_logging()

    content = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert "unexpected error in thread worker-x" in content
    assert "thread-boom" in content


class _Day:
    """A settable clock for the handler."""

    def __init__(self, day: date) -> None:
        self.day = day

    def __call__(self) -> date:
        return self.day


def _handler(folder: Path, clock: _Day, limit: int = 10_000) -> logging.Logger:
    logger = logging.getLogger("docsearch.test-daily")
    logger.propagate = False
    for old in list(logger.handlers):
        logger.removeHandler(old)
    handler = DailyFileHandler(folder, today=clock, limit=limit)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


def test_each_day_has_its_own_file(tmp_path: Path) -> None:
    clock = _Day(date(2026, 12, 10))
    logger = _handler(tmp_path, clock)

    logger.info("first day")
    clock.day = date(2026, 12, 11)
    logger.info("second day")

    assert (tmp_path / "docsearch-2026-12-10.log").read_text(encoding="utf-8") == "INFO first day\n"
    assert (tmp_path / "docsearch-2026-12-11.log").read_text(encoding="utf-8") == (
        "INFO second day\n"
    )


def test_a_full_day_keeps_only_warnings_and_errors(tmp_path: Path) -> None:
    logger = _handler(tmp_path, _Day(date(2026, 12, 10)), limit=20)

    logger.info("x" * 30)
    logger.info("dropped")
    logger.warning("kept")

    text = (tmp_path / "docsearch-2026-12-10.log").read_text(encoding="utf-8")
    assert "dropped" not in text
    assert text.endswith("WARNING kept\n")


def test_no_file_stays_open_so_it_can_be_deleted(tmp_path: Path) -> None:
    logger = _handler(tmp_path, _Day(date(2026, 12, 10)))
    logger.info("line")

    (tmp_path / "docsearch-2026-12-10.log").unlink()
    logger.info("after delete")

    assert (tmp_path / "docsearch-2026-12-10.log").read_text(encoding="utf-8") == (
        "INFO after delete\n"
    )


def test_prune_keeps_the_last_days_and_removes_old_rotating_files(tmp_path: Path) -> None:
    today = date(2026, 12, 10)
    for age in (0, 29, 30, 200):
        (tmp_path / log_file_name(today - timedelta(days=age))).write_text("x", encoding="utf-8")
    (tmp_path / OLD_LOG_FILE_NAME).write_text("x", encoding="utf-8")
    (tmp_path / f"{OLD_LOG_FILE_NAME}.1").write_text("x", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not ours", encoding="utf-8")

    deleted = prune_logs(tmp_path, 30, today)

    assert deleted == 4
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        log_file_name(today - timedelta(days=29)),
        log_file_name(today),
        "notes.txt",
    ]


def test_prune_of_a_missing_folder_deletes_nothing(tmp_path: Path) -> None:
    assert prune_logs(tmp_path / "missing", 90, date(2026, 12, 10)) == 0
