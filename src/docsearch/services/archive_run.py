"""The extraction run: works through a plan one archive at a time (M9-T08, D-073).

Each archive is hashed, listed and checked, then extracted into a partial folder that is
renamed when complete. Its outcome (``done`` with the hash, or ``failed`` with a reason) is
written in one transaction. Nested archives found in a finished folder join the queue, up to
``limits.max_depth``. One bad archive never stops the run.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from docsearch.archives import (
    ArchiveRegistry,
    check_free_space,
    check_members,
    extract_atomically,
    remove_partial,
)
from docsearch.archives.base import ArchiveReader
from docsearch.archives.writer import partial_dir_for
from docsearch.common.errors import (
    ArchiveCorruptError,
)
from docsearch.common.fs import to_os_path
from docsearch.common.hashing import hash_file
from docsearch.domain.archives import (
    ArchiveLimits,
    ArchivePlan,
    ArchiveProgress,
    ArchiveRecord,
    ArchiveRunSummary,
    ArchiveState,
    PlanAction,
    PlannedArchive,
)
from docsearch.domain.enums import FailureReason
from docsearch.index.archive_repository import ArchiveExtractionRepository
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.scanning.walker import Walker, WalkError, classify_os_error
from docsearch.services.archive_errors import failure_reason
from docsearch.services.archive_plan import (
    READ_ERRORS,
    Candidate,
    plan_item,
    read_head,
    scan_archives,
)

log = logging.getLogger("docsearch.archives")


@dataclass(frozen=True, slots=True)
class _Outcome:
    """What one successful extraction produced; written to the index as a ``done`` row."""

    size: int
    mtime_ns: int
    digest: str
    files: int
    bytes: int


@dataclass(slots=True)
class _Tally:
    """Counters of one run; ``summary`` turns them into the public result."""

    extracted: int = 0
    skipped_done: int = 0
    skipped_target_exists: int = 0
    changed: int = 0
    files_written: int = 0
    bytes_written: int = 0
    nested: int = 0
    too_deep: int = 0
    cancelled: bool = False
    failed: dict[FailureReason, int] = field(default_factory=dict)

    def add_failure(self, reason: FailureReason) -> None:
        self.failed[reason] = self.failed.get(reason, 0) + 1

    def summary(self) -> ArchiveRunSummary:
        return ArchiveRunSummary(
            extracted=self.extracted,
            skipped_done=self.skipped_done,
            skipped_target_exists=self.skipped_target_exists,
            changed=self.changed,
            failed=dict(self.failed),
            files_written=self.files_written,
            bytes_written=self.bytes_written,
            nested=self.nested,
            too_deep=self.too_deep,
            cancelled=self.cancelled,
        )


class ExtractRun:
    """One extraction run over a plan. Collaborators are injected; a run is used once."""

    def __init__(
        self,
        *,
        walker: Walker,
        registry: ArchiveRegistry,
        conn: IndexConnection,
        clock: Callable[[], datetime],
        disk_usage: Callable[[str], Any],
        limits: ArchiveLimits,
        progress: Callable[[ArchiveProgress], None] | None,
        cancel: Callable[[], bool] | None,
    ) -> None:
        self._walker = walker
        self._registry = registry
        self._conn = conn
        self._repo = ArchiveExtractionRepository(conn)
        self._clock = clock
        self._disk_usage = disk_usage
        self._limits = limits
        self._progress = progress
        self._cancel = cancel
        self._tally = _Tally()

    def run(self, plan: ArchivePlan) -> ArchiveRunSummary:
        """Clear leftovers, count the skipped archives, then extract the queued ones."""
        queue: deque[PlannedArchive] = deque()
        for item in plan.items:
            _remove_leftover(item.target)
        for item in plan.items:
            if item.action is PlanAction.EXTRACT:
                queue.append(item)
            else:
                self._count_skip(item)
        done = 0
        while queue:
            if self._cancel is not None and self._cancel():
                self._tally.cancelled = True
                break
            item = queue.popleft()
            self._report(done, done + len(queue) + 1, item.path)
            self._extract_item(item, queue)
            done += 1
        return self._tally.summary()

    def _report(self, done: int, total: int, path: Path) -> None:
        if self._progress is not None:
            self._progress(ArchiveProgress(done=done, total=total, path=path))

    def _count_skip(self, item: PlannedArchive) -> None:
        if item.action is PlanAction.SKIP_DONE:
            self._tally.skipped_done += 1
            self._refresh_done_record(item)
        elif item.action is PlanAction.SKIP_TARGET_EXISTS:
            self._tally.skipped_target_exists += 1
        elif item.action is PlanAction.CHANGED:
            self._tally.changed += 1

    def _refresh_done_record(self, item: PlannedArchive) -> None:
        """Keep size and mtime current when the hash still matches (the archive was touched)."""
        record = self._repo.get(item.path)
        if record is None or (record.size == item.size and record.mtime_ns == item.mtime_ns):
            return
        self._write(replace(record, size=item.size, mtime_ns=item.mtime_ns, updated_at=self._now()))

    def _extract_item(self, item: PlannedArchive, queue: deque[PlannedArchive]) -> None:
        try:
            outcome = self._extract_archive(item)
            self._write(self._done_record(item, outcome))
        except Exception as exc:  # one archive must never stop the run; the reason is recorded
            reason = failure_reason(exc)
            self._write(self._failed_record(item, reason))
            self._tally.add_failure(reason)
            log.warning(
                "archive not extracted",
                extra={"path": str(item.path), "reason": str(reason)},
            )
            return
        self._tally.extracted += 1
        self._tally.files_written += outcome.files
        self._tally.bytes_written += outcome.bytes
        log.info(
            "archive extracted",
            extra={"path": str(item.path), "files": outcome.files, "bytes": outcome.bytes},
        )
        self._queue_nested(item, queue)

    def _extract_archive(self, item: PlannedArchive) -> _Outcome:
        """Hash, check, free-space check, then extract. Raises on any problem."""
        path = item.path
        st = Path(to_os_path(path)).stat()
        digest = hash_file(path)
        reader = self._reader_for(path)
        totals = check_members(reader.list_members(path), st.st_size, self._limits)
        check_free_space(
            path.parent, totals.total_bytes, self._limits.free_space_margin, self._disk_usage
        )
        files = extract_atomically(
            item.target, lambda partial: reader.extract(path, partial, self._limits)
        )
        return _Outcome(
            size=st.st_size,
            mtime_ns=st.st_mtime_ns,
            digest=digest,
            files=files,
            bytes=totals.total_bytes,
        )

    def _reader_for(self, path: Path) -> ArchiveReader:
        reader = self._registry.for_file(path, read_head(path))
        if reader is None:
            raise ArchiveCorruptError("the file is no longer a readable archive", path=path)
        return reader

    def _queue_nested(self, item: PlannedArchive, queue: deque[PlannedArchive]) -> None:
        """Archives inside the new folder: queued one level deeper, or counted as too deep."""
        depth = item.depth + 1
        for event in scan_archives(self._walker, self._registry, item.target):
            if isinstance(event, WalkError):
                log.warning(
                    "archive folder entry not read",
                    extra={"path": str(event.path), "reason": str(event.reason)},
                )
                continue
            if depth > self._limits.max_depth:
                self._tally.too_deep += 1
                continue
            self._queue_one_nested(event, depth, queue)

    def _queue_one_nested(
        self, candidate: Candidate, depth: int, queue: deque[PlannedArchive]
    ) -> None:
        try:
            planned = plan_item(self._repo, candidate, depth)
        except READ_ERRORS as exc:
            reason = failure_reason(exc)
            self._tally.add_failure(reason)
            log.warning(
                "nested archive not planned",
                extra={"path": str(candidate.entry.path), "reason": str(reason)},
            )
            return
        if planned.action is PlanAction.EXTRACT:
            queue.append(planned)
            self._tally.nested += 1
        else:
            self._count_skip(planned)

    def _done_record(self, item: PlannedArchive, outcome: _Outcome) -> ArchiveRecord:
        return ArchiveRecord(
            archive_path=item.path,
            size=outcome.size,
            mtime_ns=outcome.mtime_ns,
            hash=outcome.digest,
            target_path=item.target,
            state=ArchiveState.DONE,
            reason=None,
            files=outcome.files,
            bytes=outcome.bytes,
            updated_at=self._now(),
        )

    def _failed_record(self, item: PlannedArchive, reason: FailureReason) -> ArchiveRecord:
        return ArchiveRecord(
            archive_path=item.path,
            size=item.size,
            mtime_ns=item.mtime_ns,
            hash=None,
            target_path=item.target,
            state=ArchiveState.FAILED,
            reason=reason,
            files=0,
            bytes=0,
            updated_at=self._now(),
        )

    def _now(self) -> datetime:
        return self._clock()

    def _write(self, record: ArchiveRecord) -> None:
        with UnitOfWork(self._conn):
            self._repo.upsert(record)


def _remove_leftover(target: Path) -> None:
    try:
        remove_partial(target)
    except OSError as exc:
        log.warning(
            "leftover folder not removed",
            extra={"path": str(partial_dir_for(target)), "reason": str(classify_os_error(exc))},
        )
