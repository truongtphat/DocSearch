"""Removing a watched folder takes its documents out of the index (M14-T24, D-104).

``request`` writes a pending row per removed folder (one short transaction). ``finish`` does
the work of every pending row: a folder that is itself in ``kept`` (added again, or the save
failed) only loses its row; any other folder loses every file inside it, except the files
inside a kept folder, which move to the kept folder's root row. Empty root rows of the removed
area go too. The pending row is cleared last, so a crash leaves it for the next ``finish``.

What belongs to a folder is decided by path (``common/folder_match``), never by ``root_id``,
and no file of a folder is opened: the folder may be offline. No index file is created: with
no index there is nothing to remove.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from docsearch.common.folder_match import FolderSet
from docsearch.index.control import clear_pending_removal, pending_removals
from docsearch.index.db import IndexConnection
from docsearch.index.folder_removal import (
    add_pending_removals,
    delete_failure,
    delete_root,
    iter_failure_rows,
    iter_file_rows,
    list_root_rows,
    root_has_files,
    set_file_root,
)
from docsearch.index.repositories import FileRepository
from docsearch.services.indexing_writes import IndexWriter

log = logging.getLogger("docsearch.folder_removal")


class CopyPruner(Protocol):
    """The part of ``CopyService`` a removal uses: copies whose content is gone."""

    def prune_orphans(self) -> int:
        """Delete the copies no indexed file has any more; return how many."""
        ...


class PreviewForgetter(Protocol):
    """The part of ``PreviewCache`` a removal uses: drop the cached preview of a path."""

    def forget(self, path: Path) -> None:
        """Delete the cached preview of ``path``; a missing one is fine."""
        ...


@dataclass(frozen=True, slots=True)
class RemovalReport:
    """The folders whose removal finished in this call, and the number of files deleted."""

    folders: tuple[Path, ...] = ()
    files: int = 0


class FolderRemovalService:
    """Writes and completes folder removals. Every collaborator is injected."""

    def __init__(
        self,
        *,
        connect: Callable[[], IndexConnection],
        index_exists: Callable[[], bool],
        clock: Callable[[], datetime],
        copies: CopyPruner,
        preview: PreviewForgetter,
    ) -> None:
        self._connect = connect
        self._index_exists = index_exists
        self._clock = clock
        self._copies = copies
        self._preview = preview
        self._turn = threading.Lock()

    @contextmanager
    def turn(self) -> Iterator[None]:
        """One caller at a time, for the steps around ``finish`` (stop and start the indexer)."""
        with self._turn:
            yield

    def remove(self, folders: Sequence[Path], kept: Sequence[Path]) -> RemovalReport:
        """Mark ``folders`` as removed, then finish every pending removal against ``kept``."""
        self.request(folders)
        return self.finish(kept)

    def request(self, folders: Sequence[Path]) -> None:
        """Write the pending rows of ``folders``; nothing happens without an index file."""
        if not folders or not self._index_exists():
            return
        conn = self._connect()
        try:
            add_pending_removals(conn, folders)
        finally:
            conn.close()

    def finish(self, kept: Sequence[Path]) -> RemovalReport:
        """Complete every pending removal. ``kept`` are the folders that stay watched."""
        if not self._index_exists():
            return RemovalReport()
        conn = self._connect()
        try:
            pending = [Path(text) for text in pending_removals(conn)]
            if not pending:
                return RemovalReport()
            report = self._finish_pending(conn, pending, FolderSet(kept))
        finally:
            conn.close()
        if report.folders:
            self._copies.prune_orphans()
        return report

    def _finish_pending(
        self, conn: IndexConnection, pending: list[Path], kept: FolderSet
    ) -> RemovalReport:
        gone = [folder for folder in pending if not kept.has_same(folder)]
        files = 0
        if gone:
            files = self._remove_inside(conn, FolderSet(gone), kept)
        for folder in pending:
            clear_pending_removal(conn, str(folder))
        for folder in gone:
            log.info("folder removed from the index: %s", folder)
        log.info("folder removal: %d folder(s), %d file(s) deleted", len(gone), files)
        return RemovalReport(folders=tuple(gone), files=files)

    def _remove_inside(self, conn: IndexConnection, area: FolderSet, kept: FolderSet) -> int:
        """Delete what is inside ``area`` and outside ``kept``; return the files deleted."""
        writer = IndexWriter(conn, self._clock)
        deleted = self._sweep_files(conn, writer, area, kept)
        for failure_id, path in iter_failure_rows(conn):
            if area.contains(path) and not kept.contains(path):
                delete_failure(conn, failure_id)
        for root_id, path in list_root_rows(conn):
            if (
                area.contains(path)
                and not kept.has_same(path)
                and not root_has_files(conn, root_id)
            ):
                delete_root(conn, root_id)
        return deleted

    def _sweep_files(
        self, conn: IndexConnection, writer: IndexWriter, area: FolderSet, kept: FolderSet
    ) -> int:
        roots = dict(list_root_rows(conn))
        kept_roots: dict[Path, int] = {}
        deleted = 0
        for file_id, path, root_id in iter_file_rows(conn):
            owner = kept.containing(path)
            if owner is not None:
                if _is_removed_root(roots.get(root_id), area, kept):
                    if owner not in kept_roots:
                        kept_roots[owner] = writer.ensure_root(owner)
                    set_file_root(conn, file_id, kept_roots[owner])
                continue
            if area.contains(path):
                deleted += self._delete_file(conn, writer, file_id, path)
        return deleted

    def _delete_file(
        self, conn: IndexConnection, writer: IndexWriter, file_id: int, path: Path
    ) -> int:
        record = FileRepository(conn).get_by_id(file_id)
        if record is None:
            return 0
        writer.write_deleted(record)
        self._preview.forget(path)
        return 1


def _is_removed_root(root: Path | None, area: FolderSet, kept: FolderSet) -> bool:
    """True when a file's root row belongs to the removed area (and is not a kept folder)."""
    return root is not None and area.contains(root) and not kept.has_same(root)
