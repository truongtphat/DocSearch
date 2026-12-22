"""Helpers for the folder-removal tests (M14-T24): a real temporary index and row snapshots.

Rows are written through the repositories (the same code the indexer uses). Nothing here
touches the real data folder, the real config or the clipboard.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from docsearch.domain.enums import FailureReason, FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.copies import CopyService
from docsearch.services.copy_store import CopyStore
from docsearch.services.folder_removal import FolderRemovalService
from docsearch.services.ocr_pass import OcrPass

NOW = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)


def fixed_clock() -> datetime:
    """A constant clock, so the 30-day text window is the same in every test."""
    return NOW


class SpyPreview:
    """Records every path the removal asks to forget; raises after ``fail_after`` calls."""

    def __init__(self, fail_after: int | None = None) -> None:
        self.paths: list[Path] = []
        self._fail_after = fail_after

    def forget(self, path: Path) -> None:
        """Record ``path``; raise the test crash once the allowed number of calls is spent."""
        if self._fail_after is not None and len(self.paths) >= self._fail_after:
            raise CrashError("crash in the middle of the removal")
        self.paths.append(path)


class CrashError(RuntimeError):
    """The simulated crash of a removal."""


def open_index(tmp_path: Path) -> IndexConnection:
    """A migrated index in ``tmp_path``; the caller closes it."""
    return open_migrated_index(tmp_path / "index.db")


def add_root(conn: IndexConnection, path: Path) -> int:
    """The id of the root row of ``path`` (created when missing)."""
    with UnitOfWork(conn) as uow:
        return uow.files.ensure_root(path)


def add_file(
    conn: IndexConnection,
    root_id: int,
    path: Path,
    *,
    text: str = "alpha",
    content_hash: str | None = None,
    state: FileState = FileState.COMPLETE,
) -> int:
    """Insert a file row with one page of ``text`` (search form = ``text``); return its id."""
    record = FileRecord(
        path=path,
        size=len(text),
        mtime_ns=1_000,
        kind=FileKind.PDF,
        state=state,
        hash=content_hash,
        page_count=1,
    )
    page = PageRecord(
        number=1,
        text_original=text,
        text_search=text,
        source=TextSource.TEXT,
    )
    with UnitOfWork(conn) as uow:
        stored = uow.files.add(root_id, record)
        if stored.id is None:
            raise AssertionError("the file row has no id")
        uow.pages.replace_pages(stored.id, [page])
        return stored.id


def add_failure(conn: IndexConnection, path: Path, file_id: int | None = None) -> None:
    """Record a failure of ``path`` (with a file row when ``file_id`` is given)."""
    with UnitOfWork(conn) as uow:
        uow.failures.record(path, FailureReason.CORRUPT, NOW, file_id=file_id)


def add_ocr_job(conn: IndexConnection, file_id: int) -> None:
    """Queue one pending OCR job for page 1 of ``file_id``."""
    conn.execute("INSERT INTO ocr_jobs (file_id, page, state) VALUES (?, 1, 'pending')", (file_id,))


def fts_hits(conn: IndexConnection, word: str) -> int:
    """How many pages the accent-insensitive full-text index finds for ``word``."""
    row = conn.execute("SELECT COUNT(*) FROM pages_fts WHERE pages_fts MATCH ?", (word,)).fetchone()
    return int(row[0])


def trigram_hits(conn: IndexConnection, word: str) -> int:
    """How many pages the trigram index finds for ``word`` (fuzzy search, M3-T10)."""
    row = conn.execute("SELECT COUNT(*) FROM pages_tri WHERE pages_tri MATCH ?", (word,)).fetchone()
    return int(row[0])


def fts_integrity_ok(conn: IndexConnection) -> bool:
    """True when both full-text tables pass SQLite's integrity check."""
    for table in ("pages_fts", "pages_exact", "pages_tri"):
        try:
            conn.execute(f"INSERT INTO {table}({table}) VALUES ('integrity-check')")
        except sqlite3.DatabaseError:
            return False
    return True


def snapshot(conn: IndexConnection) -> dict[str, list[tuple[object, ...]]]:
    """Every row the removal may touch, as plain tuples (for before/after comparisons)."""
    queries = {
        "roots": "SELECT id, path, online FROM roots ORDER BY id",
        "files": "SELECT id, root_id, path, size, mtime_ns, state FROM files ORDER BY id",
        "pages": "SELECT file_id, number, text_original FROM pages ORDER BY file_id, number",
        "failures": "SELECT path, reason, file_id FROM failures ORDER BY path",
        "ocr_jobs": "SELECT file_id, page, state FROM ocr_jobs ORDER BY file_id, page",
    }
    return {
        name: [tuple(row) for row in conn.execute(sql).fetchall()] for name, sql in queries.items()
    }


def rows_of_folder(
    rows: Sequence[tuple[object, ...]], column: int, folder: Path
) -> list[tuple[object, ...]]:
    """The rows whose path (column ``column``) lies in ``folder`` (test-side, by path parts)."""
    parts = folder.parts
    return [row for row in rows if Path(str(row[column])).parts[: len(parts)] == parts]


def file_ids_in(conn: IndexConnection, folder: Path) -> list[int]:
    """The ids of the file rows whose path is ``folder`` or inside it (exact path parts)."""
    rows = conn.execute("SELECT id, path FROM files ORDER BY id").fetchall()
    return [
        int(row[0]) for row in rows if Path(str(row[1])).parts[: len(folder.parts)] == folder.parts
    ]


def make_service(
    tmp_path: Path,
    conn_factory: Callable[[], IndexConnection],
    *,
    preview: SpyPreview | None = None,
    index_exists: bool = True,
) -> tuple[FolderRemovalService, SpyPreview]:
    """A removal service on the test index, with a real copy store and a spy preview cache."""
    spy = SpyPreview() if preview is None else preview
    store = CopyStore(lambda: tmp_path / "app")
    copies = CopyService(store=store, ocr=cast(OcrPass, None), connect=conn_factory)
    service = FolderRemovalService(
        connect=conn_factory,
        index_exists=lambda: index_exists,
        clock=fixed_clock,
        copies=copies,
        preview=spy,
    )
    return service, spy
