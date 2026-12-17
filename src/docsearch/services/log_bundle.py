"""Save DocSearch's own daily log files of the last days into one zip, for support (M13-T23).

``LogBundleService.save`` takes the files named ``docsearch-YYYY-MM-DD.log`` whose day is within
the last ``days`` days (today counts) and nothing else: not the old ``docsearch.log``, not a
foreign file. Entries carry the file name only, no folder. The zip is written to
``<target>.tmp`` and renamed when complete, so the temporary file never survives a call. Log
files are opened for reading only; a file that cannot be opened (a running program holds it) is
skipped and the rest are saved. Nothing is sent anywhere. The log records only counts and sizes.
"""

from __future__ import annotations

import logging
import shutil
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import IO, Final

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import _file_day, log_file_name

REASON_NO_LOGS: Final = "no_logs"
REASON_TARGET_EXISTS: Final = "target_exists"
REASON_CANNOT_WRITE: Final = "cannot_write"
REASON_BAD_DAYS: Final = "bad_days"
MIN_DAYS: Final = 1
MAX_DAYS: Final = 365
TEMP_SUFFIX: Final = ".tmp"
_LOG = logging.getLogger(__name__)


class LogBundleError(DocSearchError):
    """The log files could not be saved. ``reason`` is a stable code, never file content."""

    def __init__(self, reason: str, message: str, *, path: Path | None = None) -> None:
        super().__init__(message, path=path)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class BundleResult:
    """What was saved: the zip path, the number of log files in it and the zip's size in bytes."""

    path: Path
    files: int
    bytes: int


def check_days(days: int) -> None:
    """Raise ``LogBundleError`` (``bad_days``) unless ``days`` is in 1..365."""
    if not MIN_DAYS <= days <= MAX_DAYS:
        raise LogBundleError(REASON_BAD_DAYS, f"days must be {MIN_DAYS} to {MAX_DAYS}")


def _open_log(path: Path) -> IO[bytes]:
    """Open a log file for reading. The logger appends with shared access, so this can read it."""
    return path.open("rb")


class LogBundleService:
    """Zips the log files of the last days. Collaborators are injected so tests can fake them."""

    def __init__(
        self,
        log_dir: Path,
        *,
        today: Callable[[], date] = date.today,
        open_log: Callable[[Path], IO[bytes]] = _open_log,
    ) -> None:
        self._dir = log_dir
        self._today = today
        self._open_log = open_log

    def save(self, target: Path, days: int = 7, *, overwrite: bool = False) -> BundleResult:
        """Write the log files of the last ``days`` days to the zip ``target``.

        Raises :class:`LogBundleError` with a reason code: ``bad_days``, ``no_logs`` (no file in
        range, or none could be read), ``target_exists`` (``overwrite`` not asked for) or
        ``cannot_write`` (the target folder or file cannot be written).
        """
        check_days(days)
        sources = self._sources(days)
        _check_target(target, overwrite)
        temp = target.with_name(target.name + TEMP_SUFFIX)
        try:
            count = _write_zip(temp, sources, self._open_log)
            temp.replace(target)
        except OSError as exc:
            raise LogBundleError(
                REASON_CANNOT_WRITE, "the log bundle could not be written", path=target
            ) from exc
        finally:
            temp.unlink(missing_ok=True)
        size = target.stat().st_size
        _LOG.info("log bundle saved: %d files, %d bytes", count, size)
        return BundleResult(path=target, files=count, bytes=size)

    def _sources(self, days: int) -> list[Path]:
        """The DocSearch log files whose day is in the last ``days`` days, oldest first."""
        today = self._today()
        oldest = today - timedelta(days=days - 1)
        try:
            paths = list(self._dir.iterdir())
        except OSError as exc:
            raise LogBundleError(REASON_NO_LOGS, "there are no log files") from exc
        found = [path for path in paths if _in_range(path, oldest, today)]
        if not found:
            raise LogBundleError(REASON_NO_LOGS, "there are no log files in this period")
        return sorted(found, key=lambda path: path.name)


def _in_range(path: Path, oldest: date, today: date) -> bool:
    """True for a file named exactly like DocSearch's daily log file of a day in the range."""
    day = _file_day(path)
    return day is not None and oldest <= day <= today and path.name == log_file_name(day)


def _check_target(target: Path, overwrite: bool) -> None:
    if target.is_dir():
        raise LogBundleError(REASON_CANNOT_WRITE, "the target is a folder", path=target)
    if target.exists() and not overwrite:
        raise LogBundleError(REASON_TARGET_EXISTS, "the file already exists", path=target)


def _write_zip(temp: Path, sources: list[Path], open_log: Callable[[Path], IO[bytes]]) -> int:
    """Write the readable ``sources`` into the zip ``temp``; returns how many were written.

    A source that cannot be opened is skipped. When none could be opened, the zip is not kept
    and ``no_logs`` is raised.
    """
    written = 0
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sources:
            try:
                source = open_log(path)
            except OSError:
                continue
            with source, archive.open(path.name, "w", force_zip64=True) as entry:
                shutil.copyfileobj(source, entry)
            written += 1
    if written == 0:
        raise LogBundleError(REASON_NO_LOGS, "no log file could be read")
    return written
