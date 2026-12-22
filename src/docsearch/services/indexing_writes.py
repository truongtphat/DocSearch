"""Database writes of the indexing service: one unit of work per file event (M2-T08).

Every public method opens exactly one ``UnitOfWork``, so a failure part-way through an event
rolls the whole event back and search never sees half a file. The repositories run the SQL;
this module decides which rows an event writes.

Rules implemented here:

- Text of a removed file is kept in ``removed_files`` only when it is ``complete`` (or was
  offline and complete). A file still waiting for OCR, or failed, is not kept, so a copy that
  comes back is read again and keeps its real state.
- A content failure on a readable file leaves a ``failed`` row with no pages. A transient
  failure (locked, changed while reading, timeout) leaves the file's row untouched, so the
  next run retries it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.domain.models import FileRecord, PageRecord, RemovedFileRecord, RunSummary
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository
from docsearch.index.root_checks import mark_root_checked
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.scanning.changes import Observed
from docsearch.services.indexing_pages import ExtractionProgress

# Reasons that describe the moment, not the content: the file is retried on a later run.
TRANSIENT_REASONS: frozenset[FailureReason] = frozenset(
    {
        FailureReason.CHANGED_WHILE_READING,
        FailureReason.LOCKED,
        FailureReason.PERMISSION_DENIED,
        FailureReason.TIMEOUT,
    }
)
_KEPT_ON_REMOVE: frozenset[FileState] = frozenset({FileState.COMPLETE, FileState.OFFLINE})
# Runs inside the transaction of a file write, after its pages (M13-T06: the e-invoice rows).
AfterWrite = Callable[[UnitOfWork, int], None]


def _row_id(record: FileRecord) -> int:
    if record.id is None:
        raise ValueError("the record has no database id")
    return record.id


def _new_row(observed: Observed, kind: FileKind) -> FileRecord:
    return FileRecord(
        path=observed.path,
        size=observed.size,
        mtime_ns=observed.mtime_ns,
        kind=kind,
        hash=observed.hash,
    )


def _online_state(state: FileState) -> FileState:
    """An offline row that is found again is complete (its pages are kept)."""
    return FileState.COMPLETE if state is FileState.OFFLINE else state


@dataclass(frozen=True, slots=True)
class FileTarget:
    """One file of an event: its root, what was observed, its row (if any) and its kind."""

    root_id: int
    observed: Observed
    record: FileRecord | None
    kind: FileKind


class IndexWriter:
    """Writes the rows of one indexing run. The connection is owned by the caller."""

    def __init__(self, conn: IndexConnection, clock: Callable[[], datetime]) -> None:
        self._conn = conn
        self._clock = clock

    def start_run(self, kind: RunKind, started: datetime) -> int:
        """Open a ``runs`` row and return its id."""
        with UnitOfWork(self._conn) as uow:
            return uow.runs.start(kind, started)

    def finish_run(self, run_id: int, summary: RunSummary) -> None:
        """Store the counters of run ``run_id``."""
        with UnitOfWork(self._conn) as uow:
            uow.runs.finish(run_id, summary)

    def purge_removed(self, cutoff: datetime) -> int:
        """Delete removed-file text older than ``cutoff``; return how many rows went."""
        with UnitOfWork(self._conn) as uow:
            return uow.removed_files.purge_before(cutoff)

    def root_is_empty(self, root_id: int) -> bool:
        """True when no file of the root is in the index (M10-T08: said in the log)."""
        return next(FileRepository(self._conn).iter_by_root(root_id, batch_size=1), None) is None

    def ensure_root(self, root: Path) -> int:
        """Return the id of ``root``, creating its row when needed."""
        with UnitOfWork(self._conn) as uow:
            return uow.files.ensure_root(root)

    def mark_checked(self, root_id: int, when: datetime) -> None:
        """Stamp the root as checked to the end at ``when`` (M14-T14; see ``index/root_checks``)."""
        with UnitOfWork(self._conn):
            mark_root_checked(self._conn, root_id, when)

    def write_content(
        self,
        target: FileTarget,
        pages: Iterator[PageRecord],
        progress: ExtractionProgress,
        after: AfterWrite | None = None,
    ) -> None:
        """Replace the pages of a new or changed file, and its row, in one transaction.

        ``pages`` is consumed here; if it raises, nothing is written. The invoice rows of the
        file go (a file that is no longer an e-invoice keeps none); ``after`` then stores the
        new ones in the same transaction.
        """
        observed = target.observed
        with UnitOfWork(self._conn) as uow:
            base = self._base_row(uow, target)
            uow.pages.replace_pages(_row_id(base), pages)
            uow.invoices.delete_for_file(_row_id(base))
            uow.files.update(
                replace(
                    base,
                    size=observed.size,
                    mtime_ns=observed.mtime_ns,
                    kind=target.kind,
                    hash=observed.hash,
                    state=progress.state(),
                    page_count=progress.units,
                ),
                indexed_at=self._clock(),
            )
            uow.failures.clear(observed.path)
            if after is not None:
                after(uow, _row_id(base))

    def write_failure(self, target: FileTarget, reason: FailureReason, detail: str) -> None:
        """Record a failed file. Content failures also mark the row ``failed`` without pages."""
        with UnitOfWork(self._conn) as uow:
            base = self._mark_failed(uow, target) if reason not in TRANSIENT_REASONS else None
            if base is None:
                base = target.record
            file_id = None if base is None else _row_id(base)
            uow.failures.record(
                target.observed.path, reason, self._clock(), detail=detail, file_id=file_id
            )

    def _base_row(self, uow: UnitOfWork, target: FileTarget) -> FileRecord:
        """The existing row of the target, or a new row inserted in the open transaction.

        A row that appeared after the change was detected (another indexer process, such as the
        app's background indexer, saved the file meanwhile) is reused, not inserted twice:
        the file is not stopped by "duplicate path" (M10-T08).
        """
        if target.record is not None:
            return target.record
        existing = uow.files.get_by_path(target.observed.path)
        if existing is not None:
            return existing
        return uow.files.add(target.root_id, _new_row(target.observed, target.kind))

    def _mark_failed(self, uow: UnitOfWork, target: FileTarget) -> FileRecord:
        base = self._base_row(uow, target)
        observed = target.observed
        uow.pages.replace_pages(_row_id(base), ())
        uow.invoices.delete_for_file(_row_id(base))
        uow.files.update(
            replace(
                base,
                size=observed.size,
                mtime_ns=observed.mtime_ns,
                kind=target.kind,
                hash=observed.hash,
                state=FileState.FAILED,
                page_count=0,
            )
        )
        return base

    def record_failure(
        self, path: Path, reason: FailureReason, detail: str, file_id: int | None
    ) -> None:
        """Record a failure that has no content to write (a walk error)."""
        with UnitOfWork(self._conn) as uow:
            uow.failures.record(path, reason, self._clock(), detail=detail, file_id=file_id)

    def write_touched(self, record: FileRecord, observed: Observed) -> None:
        """Update size and time of a file whose content did not change. Pages are kept."""
        with UnitOfWork(self._conn) as uow:
            uow.files.update(
                replace(
                    record,
                    size=observed.size,
                    mtime_ns=observed.mtime_ns,
                    state=_online_state(record.state),
                )
            )

    def write_offline(self, record: FileRecord) -> None:
        """Mark a complete file offline because its root cannot be reached. Nothing is deleted.

        A file still waiting for OCR keeps ``ocr_pending``: it becomes ``offline`` only when
        complete, so that when the root returns its scanned pages are still OCR-ed (M3-T08).
        """
        if record.state in (FileState.OFFLINE, FileState.OCR_PENDING):
            return
        with UnitOfWork(self._conn) as uow:
            uow.files.update(replace(record, state=FileState.OFFLINE))

    def write_moved(
        self,
        root_id: int,
        observed: Observed,
        kind: FileKind,
        *,
        old: FileRecord | None,
        removed: RemovedFileRecord | None,
        after: AfterWrite | None = None,
    ) -> None:
        """Give a moved file its new row and the text of the old one (no extraction).

        ``old`` is the row of the same run (its pages are copied and the row deleted);
        ``removed`` is the ``removed_files`` copy when the old row is already gone. ``after``
        stores what the new row needs (the invoice of a moved e-invoice) in the same transaction.
        """
        with UnitOfWork(self._conn) as uow:
            if uow.files.get_by_path(observed.path) is not None:
                # Another indexer recorded the move meanwhile (M10-T08): drop the old row only.
                if old is not None:
                    uow.failures.clear(old.path)
                    uow.files.delete(_row_id(old))
                return
            pages, state, count = self._moved_text(uow, old, removed)
            new = uow.files.add(
                root_id,
                FileRecord(
                    path=observed.path,
                    size=observed.size,
                    mtime_ns=observed.mtime_ns,
                    kind=kind,
                    state=state,
                    hash=observed.hash,
                    page_count=count,
                ),
            )
            uow.pages.replace_pages(_row_id(new), pages)
            uow.failures.clear(observed.path)
            if old is not None:
                uow.failures.clear(old.path)
                uow.files.delete(_row_id(old))
            if after is not None:
                after(uow, _row_id(new))

    def _moved_text(
        self,
        uow: UnitOfWork,
        old: FileRecord | None,
        removed: RemovedFileRecord | None,
    ) -> tuple[tuple[PageRecord, ...], FileState, int]:
        if old is not None:
            pages = tuple(uow.pages.iter_pages(_row_id(old)))
            count = len(pages) if old.page_count is None else old.page_count
            return pages, _online_state(old.state), count
        if removed is not None:
            return removed.pages, FileState.COMPLETE, len(removed.pages)
        raise ValueError("a move needs the old record or the removed text")

    def write_deleted(self, record: FileRecord) -> None:
        """Delete a file row and its pages; keep the text for 30 days when it was complete."""
        with UnitOfWork(self._conn) as uow:
            file_id = _row_id(record)
            if record.hash is not None and record.state in _KEPT_ON_REMOVE:
                pages = tuple(uow.pages.iter_pages(file_id))
                uow.removed_files.add(
                    RemovedFileRecord(hash=record.hash, pages=pages, removed_at=self._clock())
                )
            uow.failures.clear(record.path)
            uow.files.delete(file_id)
