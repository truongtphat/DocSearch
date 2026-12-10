"""Application logging to one file per day, kept for a set number of days.

Rule: log paths and reason codes, never document text. A record that carries the
``TEXT_FLAG`` extra attribute is dropped by ``NoDocumentTextFilter`` as a safety net.

The desktop app, the CLI and the background indexer all log to the same daily file
``docsearch-YYYY-MM-DD.log`` (M10-T07, D-077); each line carries the process id. Files are
only appended to, never renamed, so several processes can share them. A day's file stops
taking INFO lines at ``DAILY_LIMIT_BYTES`` (warnings and errors still go in), and files older
than the kept number of days are deleted by :func:`prune_logs`. Logging never stops the
program: if the log file cannot be opened, the program runs on without a file handler.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from types import TracebackType

LOG_FILE_PREFIX = "docsearch-"
LOG_FILE_SUFFIX = ".log"
OLD_LOG_FILE_NAME = "docsearch.log"  # before M10-T07: one rotating file
TEXT_FLAG = "contains_document_text"
DAILY_LIMIT_BYTES = 20_000_000
_LOGGER_NAME = "docsearch"
_FORMAT = "%(asctime)s [%(process)d] %(levelname)s %(name)s: %(message)s"


def log_file_name(day: date) -> str:
    """The name of the log file of ``day``, for example ``docsearch-2026-12-10.log``."""
    return f"{LOG_FILE_PREFIX}{day.isoformat()}{LOG_FILE_SUFFIX}"


class NoDocumentTextFilter(logging.Filter):
    """Reject any record flagged as containing document text."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Return False when the record carries ``TEXT_FLAG`` set to a true value."""
        return not getattr(record, TEXT_FLAG, False)


class DailyFileHandler(logging.Handler):
    """Append each record to the file of its day in ``folder``.

    The file is opened, written and closed for every record, so no file stays open: several
    processes can share it, and "Delete index" can remove it while the app runs. Once the day's
    file holds ``limit`` bytes, only WARNING and above are written.
    """

    def __init__(
        self,
        folder: Path,
        *,
        today: Callable[[], date] = date.today,
        limit: int = DAILY_LIMIT_BYTES,
    ) -> None:
        super().__init__()
        self.folder = folder
        self._today = today
        self._limit = limit
        folder.mkdir(parents=True, exist_ok=True)  # OSError here when it cannot be made
        if not os.access(folder, os.W_OK):
            raise PermissionError(f"log folder is not writable: {folder}")

    @property
    def path(self) -> Path:
        """The file written now."""
        return self.folder / log_file_name(self._today())

    def emit(self, record: logging.LogRecord) -> None:
        """Write ``record`` to today's file, unless the file is full and the record is minor."""
        try:
            target = self.path
            if record.levelno < logging.WARNING and _size(target) >= self._limit:
                return
            text = self.format(record) + "\n"
            self.folder.mkdir(parents=True, exist_ok=True)
            with target.open("a", encoding="utf-8") as stream:
                stream.write(text)
        except Exception:
            self.handleError(record)


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _file_handlers(logger: logging.Logger) -> list[DailyFileHandler]:
    return [handler for handler in logger.handlers if isinstance(handler, DailyFileHandler)]


def setup_logging(log_dir: Path, *, level: int = logging.INFO) -> logging.Logger:
    """Configure the ``docsearch`` logger to write daily files in ``log_dir``.

    Calling it again for the same directory adds no second handler; calling it for another
    directory closes the old file handler first, so a process writes to one folder only.
    A log folder that cannot be written leaves the logger without a file handler (no error).
    """
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)
    for handler in _file_handlers(logger):
        if handler.folder == log_dir:
            return logger
        handler.close()
        logger.removeHandler(handler)
    try:
        new = DailyFileHandler(log_dir)
    except OSError:
        return logger
    new.setFormatter(logging.Formatter(_FORMAT))
    new.addFilter(NoDocumentTextFilter())
    logger.addHandler(new)
    return logger


def close_logging() -> None:
    """Close and remove the file handler of the ``docsearch`` logger, if any."""
    logger = logging.getLogger(_LOGGER_NAME)
    for handler in _file_handlers(logger):
        handler.close()
        logger.removeHandler(handler)


def _file_day(path: Path) -> date | None:
    name = path.name
    if not (name.startswith(LOG_FILE_PREFIX) and name.endswith(LOG_FILE_SUFFIX)):
        return None
    try:
        return date.fromisoformat(name[len(LOG_FILE_PREFIX) : -len(LOG_FILE_SUFFIX)])
    except ValueError:
        return None


def prune_logs(log_dir: Path, keep_days: int, today: date) -> int:
    """Delete daily log files older than ``keep_days`` and the old rotating files.

    Returns how many files were deleted. A file that cannot be deleted (open in another
    process) is left for the next start. Only DocSearch's own log files are touched.
    """
    oldest = today - timedelta(days=keep_days - 1)
    deleted = 0
    try:
        paths = list(log_dir.iterdir())
    except OSError:
        return 0
    for path in paths:
        day = _file_day(path)
        old_rotating = path.name == OLD_LOG_FILE_NAME or path.name.startswith(
            OLD_LOG_FILE_NAME + "."
        )
        if not old_rotating and (day is None or day >= oldest):
            continue
        try:
            path.unlink()
        except OSError:
            continue
        deleted += 1
    return deleted


def log_uncaught_errors() -> None:
    """Log any error that would end the program or a thread, with its traceback (M10-T07).

    The previous hooks still run afterwards, so console output is unchanged. Called once by
    each program entry point (desktop app, CLI); tracebacks hold code lines, never document text.
    """
    logger = logging.getLogger(_LOGGER_NAME)
    previous_hook = sys.excepthook
    previous_thread_hook = threading.excepthook

    def hook(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        if not issubclass(kind, KeyboardInterrupt):
            logger.critical("unexpected error", exc_info=(kind, error, trace))
        previous_hook(kind, error, trace)

    def thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None and not isinstance(args.exc_value, SystemExit):
            name = args.thread.name if args.thread is not None else "?"
            logger.critical(
                "unexpected error in thread %s",
                name,
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        previous_thread_hook(args)

    sys.excepthook = hook
    threading.excepthook = thread_hook
