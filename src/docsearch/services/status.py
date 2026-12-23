"""Status service: the report behind ``docsearch status`` and the OCR pause/resume (M3-T11).

``snapshot`` never creates an index: when ``index.db`` does not exist yet it returns an empty
report with ``indexed=False``. ``pause_ocr`` and ``resume_ocr`` write the OCR control state
that the worker pool reads before each claim (see ``jobs/control.py``).

The rate is the number of OCR pages completed in the last 5 minutes divided by 5 (pages per
minute, from ``ocr_jobs.done_at``). The ETA is the pages still pending or running divided by
that rate. Both are ``None`` when they cannot be computed (no completion in the window).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from docsearch.common.fs import to_os_path
from docsearch.common.paths import db_path
from docsearch.domain.enums import DaemonActivity, FileKind, FileState
from docsearch.domain.models import RunSummary
from docsearch.domain.status import FolderStatus, OcrProgress, Problem, StatusReport
from docsearch.fields.base import RULES_VERSION, DocumentReaderRegistry
from docsearch.index.codec import from_db_time
from docsearch.index.control import ACTIVITY_KEY, OCR_UNAVAILABLE_KEY, read_control
from docsearch.index.db import IndexConnection
from docsearch.index.field_pass_queries import failed_count, waiting_count
from docsearch.index.requeue import requeue_all, requeue_file
from docsearch.index.status_queries import (
    current_activity,
    failures_by_reason,
    files_by_kind,
    files_by_state,
    folder_row,
    latest_run,
    problem_by_path,
    problem_count,
    problems,
    recent_runs,
    stored_pages,
)
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.jobs.queue import Clock, OcrJobQueue, SystemClock
from docsearch.services.indexing import open_default_index

RATE_WINDOW = timedelta(minutes=5)
RECENT_RUNS = 20
# The one place this wording lives: the index command prints it after a run that left OCR paused.
OCR_PAUSED_NOTICE = "OCR is paused - run docsearch resume"


def default_index_exists() -> bool:
    """True when the index database file is already on disk."""
    return db_path().is_file()


def folder_online(root: Path) -> bool:
    """True when the folder ``root`` exists now.

    It can hang on a network drive, so it is called on a worker thread only.
    """
    return Path(to_os_path(root)).is_dir()


class StatusService:
    """Reads the index for the status report and changes the OCR run state."""

    def __init__(
        self,
        connect: Callable[[], IndexConnection] = open_default_index,
        exists: Callable[[], bool] = default_index_exists,
        clock: Clock | None = None,
        online: Callable[[Path], bool] = folder_online,
        readers: DocumentReaderRegistry | None = None,
    ) -> None:
        self._connect = connect
        self._exists = exists
        self._clock = SystemClock() if clock is None else clock
        self._online = online
        self._fields_registered = readers is not None and bool(readers.doc_types())

    def snapshot(self) -> StatusReport:
        """Return the status of the index; an empty report when no index exists yet."""
        if not self._exists():
            return StatusReport(indexed=False)
        conn = self._connect()
        try:
            return _read_report(conn, self._clock.now(), self._fields_registered)
        finally:
            conn.close()

    def folders(self, roots: Sequence[Path]) -> tuple[FolderStatus, ...]:
        """The Overview's rows: one per watched folder, in the order of ``roots`` (M14-T14).

        The online flag is checked first, then the index is read. Call it on a worker thread.
        """
        online = tuple(self._online(root) for root in roots)
        empty = tuple(
            FolderStatus(path=root, files=0, last_checked=None, online=flag)
            for root, flag in zip(roots, online, strict=True)
        )
        return self._read(
            lambda conn: tuple(
                _folder_status(conn, root, flag) for root, flag in zip(roots, online, strict=True)
            ),
            empty,
        )

    def recent_runs(self, limit: int = RECENT_RUNS) -> tuple[RunSummary, ...]:
        """The newest ``limit`` indexing runs, newest first; empty when no index exists."""
        return self._read(lambda conn: recent_runs(conn, limit), ())

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        """One page of failed paths (``limit`` rows from ``offset``); never the whole list."""
        return self._read(lambda conn: problems(conn, limit, offset), ())

    def problem_count(self) -> int:
        """How many failed paths the index holds; 0 when no index exists."""
        return self._read(problem_count, 0)

    def find_problem(self, path: Path) -> Problem | None:
        """The problem list row of ``path`` (case-insensitive); ``None`` when it is not listed."""
        return self._read(lambda conn: problem_by_path(conn, path), None)

    def retry(self, file_id: int) -> None:
        """Re-queue the failed file ``file_id`` for the next pass (see ``index/requeue.py``).

        The original file is never opened. Does nothing when no index exists.
        """
        self._write(lambda conn: requeue_file(conn, file_id))

    def retry_all(self) -> int:
        """Re-queue every failed file that has an index row; return how many were queued."""
        return self._read(requeue_all, 0)

    def _read[T](self, action: Callable[[IndexConnection], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        if not self._exists():
            return empty
        conn = self._connect()
        try:
            return action(conn)
        finally:
            conn.close()

    def _write(self, action: Callable[[IndexConnection], None]) -> None:
        self._read(action, None)

    def pause_ocr(self) -> OcrRunState:
        """Ask the OCR workers to take no new page; return the state now stored."""
        return self._set_ocr(OcrRunState.PAUSED)

    def resume_ocr(self) -> OcrRunState:
        """Let the OCR workers claim pages again; return the state now stored."""
        return self._set_ocr(OcrRunState.RUN)

    def _set_ocr(self, state: OcrRunState) -> OcrRunState:
        conn = self._connect()
        try:
            control = OcrControl(conn)
            control.set_state(state)
            return control.get_state()
        finally:
            conn.close()


def _read_report(conn: IndexConnection, now: datetime, fields_registered: bool) -> StatusReport:
    waiting, failed = _field_counts(conn, fields_registered)
    return StatusReport(
        indexed=True,
        fields_waiting=waiting,
        fields_failed=failed,
        files_by_state=_all_states(files_by_state(conn)),
        ocr=_ocr_progress(conn, now),
        last_run=latest_run(conn),
        failures_by_reason=failures_by_reason(conn),
        current=current_activity(conn),
        step=_daemon_step(conn),
        files_by_kind=_all_kinds(files_by_kind(conn)),
        pages=stored_pages(conn),
    )


def _field_counts(conn: IndexConnection, registered: bool) -> tuple[int, int]:
    """Files waiting for the field pass and failed reads (M15-T07); zero with no reader."""
    if not registered:
        return 0, 0
    return waiting_count(conn, RULES_VERSION), failed_count(conn, RULES_VERSION)


def _folder_status(conn: IndexConnection, root: Path, online: bool) -> FolderStatus:
    row = folder_row(conn, root)
    if row is None:
        return FolderStatus(path=root, files=0, last_checked=None, online=online)
    files, seen = row
    checked = None if seen is None else from_db_time(seen)
    return FolderStatus(path=root, files=files, last_checked=checked, online=online)


def _daemon_step(conn: IndexConnection) -> DaemonActivity | None:
    """What the daemon last wrote to ``daemon_activity``; ``None`` when nothing or unknown."""
    raw = read_control(conn, ACTIVITY_KEY)
    if raw is None:
        return None
    try:
        return DaemonActivity(raw)
    except ValueError:
        return None


def _all_states(counts: Mapping[FileState, int]) -> Mapping[FileState, int]:
    return {state: counts.get(state, 0) for state in FileState}


def _all_kinds(counts: Mapping[FileKind, int]) -> Mapping[FileKind, int]:
    return {kind: counts.get(kind, 0) for kind in FileKind}


def _ocr_progress(conn: IndexConnection, now: datetime) -> OcrProgress:
    queue = OcrJobQueue(conn, SystemClock())
    counts = queue.counts()
    progress = OcrProgress(
        done=counts.done,
        total=counts.pending + counts.running + counts.done + counts.failed,
        running=counts.running,
        failed=counts.failed,
        paused=OcrControl(conn).get_state() is OcrRunState.PAUSED,
        unavailable=read_control(conn, OCR_UNAVAILABLE_KEY),
    )
    rate = rate_per_minute(queue.done_since(now - RATE_WINDOW))
    return replace(
        progress,
        pages_per_minute=rate,
        eta_seconds=eta_seconds(progress.remaining, rate),
    )


def rate_per_minute(completed_in_window: int) -> float | None:
    """Pages per minute over the rate window; ``None`` when nothing completed in it."""
    if completed_in_window < 1:
        return None
    return completed_in_window / (RATE_WINDOW / timedelta(minutes=1))


def eta_seconds(remaining: int, rate: float | None) -> int | None:
    """Seconds until ``remaining`` pages are done at ``rate``; 0 when nothing remains."""
    if remaining == 0:
        return 0
    if rate is None:
        return None
    return round(remaining / rate * 60)
