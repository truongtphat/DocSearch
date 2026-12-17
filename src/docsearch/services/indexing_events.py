"""Event handling of the indexing service: one change event becomes one file write (M2-T08).

``EventHandler.handle`` takes one ``ChangeItem`` from the change detector and applies it:

- New / Changed: sniff the kind, extract the pages, write them in one transaction. An
  e-invoice is read once and its invoice rows are stored in that same transaction (M13-T06);
  other XML is recorded with no pages and no failure.
- Touched: metadata only. Moved: the text is reused and nothing is extracted or OCR-ed.
- Deleted: the row and its pages go (text kept for 30 days when complete).
- Before any row of a file is replaced or removed, its OCR jobs are discarded (``discard``),
  so a result of the old version can never be stored (M3-T08).
- A changed, moved or deleted file also loses its cached preview PDF (``forget_preview``,
  M8-T13). A failing hook is logged and never fails the file.
- RootOffline: every row of the root is marked offline. Nothing is deleted.
- WalkError: recorded as a failure with its reason code.

Every file boundary catches ``Exception`` and records the failure with a reason code, so a
file is either indexed or recorded as failed. Exceptions that are not ``Exception``
(interrupts, process exit) pass through and roll the current transaction back.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState, TextSource
from docsearch.domain.models import ExtractedPage, FileRecord, PageRecord, RemovedFileRecord
from docsearch.extractors.base import ExtractorRegistry
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository, RemovedFileRepository
from docsearch.scanning.changes import (
    Changed,
    ChangeItem,
    Deleted,
    Moved,
    New,
    Observed,
    RootOffline,
    Touched,
)
from docsearch.scanning.sniff import SniffResult, kind_from_extension, sniff
from docsearch.scanning.walker import WalkError
from docsearch.services.failures import failure_reason_for
from docsearch.services.indexing_invoices import (
    InvoiceIndexer,
    PreparedInvoice,
    default_invoice_indexer,
)
from docsearch.services.indexing_pages import (
    ChangedWhileReadingError,
    ExtractionProgress,
    PageBuilder,
    stream_pages,
    verify_stamp,
)
from docsearch.services.indexing_writes import AfterWrite, FileTarget, IndexWriter

log = logging.getLogger("docsearch.indexing")


@dataclass(slots=True)
class RunCounts:
    """Counters of one run, copied into the ``runs`` row at the end."""

    new: int = 0
    changed: int = 0
    touched: int = 0
    deleted: int = 0
    moved: int = 0
    failed: int = 0


def _reason_for(exc: Exception) -> FailureReason:
    """Map an error raised for one file to its failure code (the one mapping point here)."""
    if isinstance(exc, ChangedWhileReadingError | FileNotFoundError):
        return FailureReason.CHANGED_WHILE_READING
    return failure_reason_for(exc)


# Kinds whose folder has invoice links to refresh (M13-T07).
LINK_KINDS = frozenset({FileKind.PDF, FileKind.EINVOICE})


def _digest(observed: Observed) -> str:
    if observed.hash is None:
        raise ValueError("a moved file must carry its content hash")
    return observed.hash


class EventHandler:
    """Applies change events for one run. Collaborators are injected; counts are kept here."""

    def __init__(
        self,
        conn: IndexConnection,
        writer: IndexWriter,
        registry: ExtractorRegistry,
        builder: PageBuilder,
        sniffer: Callable[[Path], SniffResult] = sniff,
        *,
        discard: Callable[[int], None] | None = None,
        forget_preview: Callable[[Path], None] | None = None,
        invoices: InvoiceIndexer | None = None,
    ) -> None:
        self._writer = writer
        self._registry = registry
        self._builder = builder
        self._sniffer = sniffer
        self._discard = discard
        self._forget_preview = forget_preview
        self._invoices = default_invoice_indexer() if invoices is None else invoices
        self._files = FileRepository(conn)
        self._removed = RemovedFileRepository(conn)
        self.counts = RunCounts()
        # Folders where a PDF or e-invoice was added, changed, moved or deleted (M13-T07).
        self.dirty_folders: set[Path] = set()

    def handle(self, item: ChangeItem, root_id: int) -> None:
        """Apply one event of the root stored as ``root_id``."""
        match item:
            case WalkError():
                self._walk_error(item)
            case New(observed=observed):
                self._content(root_id, observed, None)
            case Changed(record=record, observed=observed):
                self._content(root_id, observed, record)
            case Touched(record=record, observed=observed):
                self._touched(record, observed)
            case Moved():
                self._moved(root_id, item)
            case Deleted(record=record):
                self._deleted(record)
            case RootOffline(root=root):
                self._offline(root_id, root)

    def _walk_error(self, item: WalkError) -> None:
        record = self._files.get_by_path(item.path)
        self.counts.failed += 1
        self._writer.record_failure(
            item.path, item.reason, item.message, None if record is None else record.id
        )
        log.warning("not indexed: %s (%s)", item.path, item.reason.value)

    def _forget(self, record: FileRecord | None) -> None:
        """Drop the OCR jobs of a row whose pages are about to be replaced or removed."""
        if record is not None and record.id is not None and self._discard is not None:
            self._discard(record.id)

    def _drop_preview(self, record: FileRecord | None) -> None:
        """Forget the cached preview of the old path of a changed, moved or deleted file."""
        if record is None or self._forget_preview is None:
            return
        try:
            self._forget_preview(record.path)
        except Exception as exc:  # optional hook: its failure must not fail the file
            log.warning("preview cache not cleared: %s (%s)", record.path, type(exc).__name__)

    def _note_dirty(self, path: Path, *kinds: FileKind | None) -> None:
        """Remember the folder of a file of a link kind, so its invoice links are refreshed."""
        if any(kind in LINK_KINDS for kind in kinds):
            self.dirty_folders.add(path.parent)

    def _content(self, root_id: int, observed: Observed, record: FileRecord | None) -> None:
        self._forget(record)
        self._drop_preview(record)
        target = FileTarget(root_id, observed, record, kind_from_extension(observed.path.name))
        ready: FileTarget | None = None
        try:
            ready = self._sniff_target(target)
            if ready is not None:
                self._extract(ready)
        except Exception as exc:  # file boundary: the failure is recorded, never dropped
            self._fail(target if ready is None else ready, _reason_for(exc), type(exc).__name__)
        sniffed = None if ready is None else ready.kind
        previous = None if record is None else record.kind
        self._note_dirty(observed.path, target.kind, sniffed, previous)

    def _sniff_target(self, target: FileTarget) -> FileTarget | None:
        """Return the target with its real kind, or ``None`` when sniffing recorded a failure."""
        sniffed = self._sniffer(target.observed.path)
        ready = replace(target, kind=sniffed.kind)
        if sniffed.failure is not None:
            self._fail(ready, sniffed.failure, "sniff")
            return None
        return ready

    def _extract(self, target: FileTarget) -> None:
        observed = target.observed
        stamp = (observed.size, observed.mtime_ns)
        after: AfterWrite | None = None
        if target.kind is FileKind.EINVOICE:
            prepared = self._invoices.prepare(observed.path)
            verify_stamp(observed.path, stamp)
            pages, progress = self._invoice_pages(prepared), ExtractionProgress(units=1)
            after = self._invoices.after_hook(prepared)
        elif target.kind is FileKind.OTHER_XML:
            self._invoices.check_other(observed.path)
            verify_stamp(observed.path, stamp)
            pages, progress = iter(()), ExtractionProgress()
        else:
            extractor = self._registry.resolve(observed.path, target.kind)
            verify_stamp(observed.path, stamp)
            progress = ExtractionProgress()
            pages = stream_pages(extractor, observed.path, stamp, progress, self._builder)
        self._writer.write_content(target, pages, progress, after=after)
        if target.record is None:
            self.counts.new += 1
        else:
            self.counts.changed += 1

    def _invoice_pages(self, prepared: PreparedInvoice) -> Iterator[PageRecord]:
        """The one searchable page of an e-invoice (its rendered text)."""
        unit = ExtractedPage(number=1, text=prepared.text, source=TextSource.TEXT)
        record = self._builder.build(unit)
        if record is not None:
            yield record

    def _fail(self, target: FileTarget, reason: FailureReason, detail: str) -> None:
        self.counts.failed += 1
        self._writer.write_failure(target, reason, detail)
        log.warning("not indexed: %s (%s)", target.observed.path, reason.value)

    def _touched(self, record: FileRecord, observed: Observed) -> None:
        self._writer.write_touched(record, observed)
        self.counts.touched += 1

    def _moved(self, root_id: int, item: Moved) -> None:
        observed = item.observed
        if item.from_record is not None:
            self._write_move(root_id, observed, item.from_record, None)
            return
        removed = self._removed.find_latest_by_hash(_digest(observed))
        if removed is None:
            # The copy in removed_files expired between detection and now: index it as new.
            self._content(root_id, observed, None)
            return
        self._write_move(root_id, observed, None, removed)

    def _write_move(
        self,
        root_id: int,
        observed: Observed,
        old: FileRecord | None,
        removed: RemovedFileRecord | None,
    ) -> None:
        self._forget(old)
        self._drop_preview(old)
        if old is not None:
            self._note_dirty(old.path, old.kind)
        target = FileTarget(root_id, observed, None, kind_from_extension(observed.path.name))
        ready: FileTarget | None = None
        try:
            ready = self._sniff_target(target)
            self._note_dirty(observed.path, target.kind, None if ready is None else ready.kind)
            if ready is None:
                return
            after = self._moved_invoice_hook(observed, ready.kind)
            self._writer.write_moved(
                root_id, observed, ready.kind, old=old, removed=removed, after=after
            )
            self.counts.moved += 1
        except Exception as exc:  # file boundary: the failure is recorded, never dropped
            self._fail(target if ready is None else ready, _reason_for(exc), type(exc).__name__)

    def _moved_invoice_hook(self, observed: Observed, kind: FileKind) -> AfterWrite | None:
        """A moved e-invoice has a new row, so its invoice is read again at the new path."""
        if kind is not FileKind.EINVOICE:
            return None
        return self._invoices.after_hook(self._invoices.prepare(observed.path))

    def _deleted(self, record: FileRecord) -> None:
        self._forget(record)
        self._drop_preview(record)
        self._note_dirty(record.path, record.kind)
        self._writer.write_deleted(record)
        self.counts.deleted += 1

    def _offline(self, root_id: int, root: Path) -> None:
        log.warning("source folder offline: %s", root)
        for record in self._files.iter_by_root(root_id):
            if record.state is FileState.OCR_PENDING:
                self._forget(record)  # queued jobs wait for the root; pass 2 re-queues them
            self._writer.write_offline(record)
