"""Searchable copies of scanned PDFs: the modes and on-demand copies (M3-T09, D-002).

Modes (``Settings.ocr_mode``): ``index-only`` (default) makes no copies; ``index+copy`` builds
the copy of each scanned file when pass 2 finishes it (see ``OcrPass.run``); ``on-demand``
runs no OCR by itself, and :meth:`CopyService.ensure_copy` makes one copy when asked.

Copies follow their source: after each indexing run, :meth:`CopyService.prune_orphans` deletes
every copy whose content hash no longer belongs to an indexed file (the file was deleted or
changed). Copies are named by content hash only.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.domain.enums import FileState
from docsearch.domain.models import FileRecord
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository
from docsearch.ocr.searchable_copy import CopyError
from docsearch.services.copy_store import CopyStore
from docsearch.services.ocr_pass import OcrPass

FINISHED_STATES = (FileState.COMPLETE, FileState.FAILED)


class CopyService:
    """Copies on demand and the clean-up of copies whose source is gone.

    Every collaborator is injected; ``ocr`` must have been built with ``store`` as its copy sink.
    """

    def __init__(
        self,
        *,
        store: CopyStore,
        ocr: OcrPass,
        connect: Callable[[], IndexConnection],
    ) -> None:
        self._store = store
        self._ocr = ocr
        self._connect = connect

    def copy_path(self, content_hash: str) -> Path:
        """Where the searchable copy of the content with ``content_hash`` is (or would be)."""
        return self._store.copy_path(content_hash)

    def file_id_for(self, path: Path) -> int | None:
        """The index id of the file stored under ``path``, or ``None`` when it is not indexed."""
        conn = self._connect()
        try:
            record = FileRepository(conn).get_by_path(path)
        finally:
            conn.close()
        return None if record is None or record.id is None else record.id

    def ensure_copy(self, file_id: int) -> Path:
        """Make sure the searchable copy of indexed file ``file_id`` exists; return its path.

        Only the scanned pages of this file are OCR'd, whatever the mode is. A file without
        scanned pages gets a copy of its pages as they are. Raises ``CopyError`` when the file
        is not indexed, its OCR did not finish (for example, its root is offline) or the copy
        was not built (pass 2 only logs that), and ``OcrError`` when the source cannot be opened.
        """
        record = self._read(file_id)
        if record is None:
            raise CopyError("the file is not in the index")
        if record.hash is None:
            raise CopyError("the file has no content hash")
        counts = self._ocr.ocr_files([record.path], with_copy=True)
        if counts.enqueued == 0:
            self._store.assemble(record)
        else:
            after = self._read(file_id)
            if after is None or after.state not in FINISHED_STATES:
                raise CopyError("OCR of the file did not finish; no copy was built")
        copy = self._store.copy_path(record.hash)
        if not copy.is_file():
            raise CopyError("the searchable copy was not built", path=record.path)
        return copy

    def remove_for(self, content_hash: str) -> bool:
        """Delete the copy with ``content_hash``; True when one was deleted."""
        return self._store.remove(content_hash)

    def prune_orphans(self) -> int:
        """Delete every copy whose content hash is not in the index; return how many.

        Also drops staged pages left by an unfinished pass 2 (nothing else uses them).
        """
        self._store.clear_staging()
        removed = 0
        conn = self._connect()
        try:
            files = FileRepository(conn)
            for content_hash in self._store.iter_copy_hashes():
                if not files.has_content_hash(content_hash) and self._store.remove(content_hash):
                    removed += 1
        finally:
            conn.close()
        return removed

    def _read(self, file_id: int) -> FileRecord | None:
        conn = self._connect()
        try:
            return FileRepository(conn).get_by_id(file_id)
        finally:
            conn.close()
