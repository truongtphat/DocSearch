"""Indexing service, pass 1: bring ``index.db`` in line with the configured folders (M2-T08).

``IndexingService.run`` opens the index, then for each configured root streams the change
events of ``ChangeDetector`` and applies them one by one (see ``indexing_events``). Each file
is written in its own transaction, so a crash leaves at most the files already committed.
After the roots, removed-file text older than 30 days is purged and the ``runs`` row gets
its counters.

Scanned pages are not OCR-ed here: their files are set to ``ocr_pending``. When an ``OcrPass``
is given (M3-T08, ``services/ocr_pass.py``), ``run`` calls it after pass 1 has finished. Every
collaborator is injected in the constructor; ``build_container`` wires the defaults.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from docsearch.common.hashing import hash_file
from docsearch.common.paths import db_path
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.extractors.base import ExtractorRegistry
from docsearch.index.db import IndexConnection, IndexDatabaseError
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, RemovedFileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.scanning.changes import (
    REMOVED_WINDOW,
    Changed,
    ChangeDetector,
    ChangeItem,
    Deleted,
    Moved,
    New,
    RootOffline,
    Touched,
)
from docsearch.scanning.sniff import SniffResult, sniff
from docsearch.scanning.walker import Walker
from docsearch.services.copies import CopyService
from docsearch.services.folder_removal import FolderRemovalService
from docsearch.services.indexing_events import EventHandler
from docsearch.services.indexing_invoices import InvoiceIndexer, full_registry
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.indexing_writes import IndexWriter
from docsearch.services.invoice_links import InvoiceLinker
from docsearch.services.ocr_pass import OcrPass
from docsearch.services.preview_cache import PreviewCache
from docsearch.text import languages
from docsearch.text.languages.base import LanguagePack
from docsearch.text.normalize import Normalizer

log = logging.getLogger("docsearch.indexing")


def _item_path(item: ChangeItem) -> Path:
    """The path a change event or walk error is about (for the log)."""
    if isinstance(item, New | Changed | Touched | Moved):
        return item.observed.path
    if isinstance(item, Deleted):
        return item.record.path
    if isinstance(item, RootOffline):
        return item.root
    return item.path


def _log_run(summary: RunSummary, folders: int) -> None:
    """One line per run with its counts, duration and speed (M10-T07)."""
    finished = summary.finished if summary.finished is not None else summary.started
    seconds = max((finished - summary.started).total_seconds(), 0.0)
    handled = summary.new + summary.changed + summary.moved
    rate = handled / seconds if seconds > 0 else 0.0
    log.info(
        "run %s finished: %d folder(s), new %d, changed %d, touched %d, deleted %d, "
        "moved %d, failed %d; duration_s=%.1f files_per_s=%.1f",
        summary.kind.value,
        folders,
        summary.new,
        summary.changed,
        summary.touched,
        summary.deleted,
        summary.moved,
        summary.failed,
        seconds,
        rate,
    )


def utc_now() -> datetime:
    """The real clock, timezone-aware (UTC)."""
    return datetime.now(UTC)


def open_default_index() -> IndexConnection:
    """Open (creating the folder and the schema when needed) the index in the app data folder."""
    path = db_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise IndexDatabaseError("cannot create the data folder", path=path.parent) from exc
    return open_migrated_index(path)


class IndexingService:
    """Pass 1 of indexing. One instance may run several times; each run opens its own connection."""

    def __init__(
        self,
        settings: Settings,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        walker: Walker | None = None,
        registry: ExtractorRegistry | None = None,
        packs: Sequence[LanguagePack] | None = None,
        sniffer: Callable[[Path], SniffResult] = sniff,
        hasher: Callable[[Path], str] = hash_file,
        clock: Callable[[], datetime] = utc_now,
        ocr: OcrPass | None = None,
        copies: CopyService | None = None,
        preview: PreviewCache | None = None,
        invoices: InvoiceIndexer | None = None,
        links: InvoiceLinker | None = None,
        removal: FolderRemovalService | None = None,
    ) -> None:
        self._settings = settings
        self._connect = connect
        self._walker = Walker.from_settings(settings) if walker is None else walker
        self._registry = full_registry() if registry is None else registry
        enabled = languages.builtin_registry().enabled(settings.languages)
        chosen = enabled if packs is None else tuple(packs)
        self._builder = make_page_builder(chosen)
        self._sniffer = sniffer
        self._hasher = hasher
        self._clock = clock
        self._ocr = ocr
        self._copies = copies
        self._preview = preview
        self._invoices = invoices
        if links is None:
            links = InvoiceLinker(Normalizer(chosen).normalize_for_search)
        self._links = links
        self._removal = removal

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        """Index ``roots`` (default: the configured roots) once and return the run's counters.

        Afterwards the searchable copies of files that are gone or changed are deleted (M3-T09).
        """
        chosen = self._settings.roots if roots is None else tuple(roots)
        self._finish_removals(chosen)
        conn = self._connect()
        try:
            summary = self._run(conn, kind, chosen)
        finally:
            conn.close()
        if self._copies is not None:
            self._copies.prune_orphans()
        if self._ocr is not None:
            self._ocr.run()
        return summary

    def _finish_removals(self, roots: Sequence[Path]) -> None:
        """Complete the folder removals left pending (M14-T24); a failure is logged, not raised."""
        if self._removal is None:
            return
        kept = (*self._settings.roots, *roots)
        try:
            self._removal.finish(kept)
        except Exception as exc:  # boundary: the removal resumes at the next run; the run goes on
            log.error(
                "folder removal not finished (%s); it resumes at the next update",
                type(exc).__name__,
            )

    def _run(self, conn: IndexConnection, kind: RunKind, roots: Sequence[Path]) -> RunSummary:
        started = self._clock()
        writer = IndexWriter(conn, self._clock)
        run_id = writer.start_run(kind, started)
        queue = OcrJobQueue(conn, SystemClock())

        def discard(file_id: int) -> None:
            queue.discard_file(file_id)

        forget_preview = None if self._preview is None else self._preview.forget
        handler = EventHandler(
            conn,
            writer,
            self._registry,
            self._builder,
            self._sniffer,
            discard=discard,
            forget_preview=forget_preview,
            invoices=self._invoices,
        )
        detector = ChangeDetector(
            self._walker,
            FileRepository(conn),
            RemovedFileRepository(conn),
            now=self._clock,
            hasher=self._hasher,
        )
        for root in roots:
            self._index_root(root, writer, handler, detector)
        linked = self._links.relink_folders(conn, handler.dirty_folders)
        log.info("invoice links refreshed: %d", linked)
        writer.purge_removed(self._clock() - REMOVED_WINDOW)
        counts = handler.counts
        summary = RunSummary(
            kind=kind,
            started=started,
            finished=self._clock(),
            new=counts.new,
            changed=counts.changed,
            touched=counts.touched,
            deleted=counts.deleted,
            moved=counts.moved,
            failed=counts.failed,
        )
        writer.finish_run(run_id, summary)
        _log_run(summary, len(roots))
        return summary

    def _index_root(
        self,
        root: Path,
        writer: IndexWriter,
        handler: EventHandler,
        detector: ChangeDetector,
    ) -> None:
        root_id = writer.ensure_root(root)
        log.info("checking folder: %s", root)
        events = 0
        offline = False
        for item in detector.detect(root, root_id):
            events += 1
            offline = offline or isinstance(item, RootOffline)
            try:
                handler.handle(item, root_id)
            except Exception:
                log.error("indexing stopped at: %s", _item_path(item), exc_info=True)
                raise
        log.info("folder checked: %s (%d changes)", root, events)
        if not offline:
            # Stamped only after a full check: an offline folder keeps its older time (M14-T14).
            writer.mark_checked(root_id, self._clock())
        if writer.root_is_empty(root_id):
            log.warning(
                "no file found in folder: %s (file types read: %s; hidden folders are skipped)",
                root,
                ", ".join(self._settings.include_globs),
            )
