"""Repositories: the only code that writes SQL for ``index.db``.

Every method takes and returns domain objects from :mod:`docsearch.domain`. The repositories
run on whatever transaction is open on their connection; :class:`UnitOfWork` opens it.
Document text is never logged here.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord, RemovedFileRecord
from docsearch.index.codec import (
    decode_pages,
    encode_pages,
    from_db_time,
    inserted_row_id,
    to_db_time,
)
from docsearch.index.db import IndexDatabaseError

DEFAULT_BATCH_SIZE = 500

_FILE_COLUMNS = "id, path, size, mtime_ns, hash, kind, state, page_count"
_PAGE_COLUMNS = "number, text_original, text_search, extra_tokens, source, ocr_conf, id"


def _file_from_row(row: tuple[object, ...]) -> FileRecord:
    return FileRecord(
        id=int(str(row[0])),
        path=Path(str(row[1])),
        size=int(str(row[2])),
        mtime_ns=int(str(row[3])),
        hash=None if row[4] is None else str(row[4]),
        kind=FileKind(str(row[5])),
        state=FileState(str(row[6])),
        page_count=None if row[7] is None else int(str(row[7])),
    )


def _page_from_row(row: tuple[object, ...]) -> PageRecord:
    return PageRecord(
        number=int(str(row[0])),
        text_original=str(row[1]),
        text_search=str(row[2]),
        extra_tokens=str(row[3]),
        source=TextSource(str(row[4])),
        ocr_confidence=None if row[5] is None else float(str(row[5])),
        id=int(str(row[6])),
    )


class FileRepository:
    """Rows of the ``files`` table and the ``roots`` they belong to."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def ensure_root(self, root: Path) -> int:
        """Return the id of the configured root ``root``, creating it if needed."""
        self._conn.execute("INSERT OR IGNORE INTO roots (path) VALUES (?)", (str(root),))
        row = self._conn.execute("SELECT id FROM roots WHERE path = ?", (str(root),)).fetchone()
        return int(row[0])

    def add(self, root_id: int, record: FileRecord) -> FileRecord:
        """Insert a new file row and return ``record`` with its database id set."""
        try:
            cursor = self._conn.execute(
                "INSERT INTO files (root_id, path, size, mtime_ns, hash, kind, state, page_count) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    root_id,
                    str(record.path),
                    record.size,
                    record.mtime_ns,
                    record.hash,
                    str(record.kind),
                    str(record.state),
                    record.page_count,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise IndexDatabaseError(
                "file cannot be added (duplicate path or unknown root)", path=record.path
            ) from exc
        return replace(record, id=inserted_row_id(cursor))

    def get_by_path(self, path: Path) -> FileRecord | None:
        """Return the file stored under ``path``, or ``None``."""
        row = self._conn.execute(
            f"SELECT {_FILE_COLUMNS} FROM files WHERE path = ?", (str(path),)
        ).fetchone()
        return None if row is None else _file_from_row(tuple(row))

    def get_by_id(self, file_id: int) -> FileRecord | None:
        """Return the file with database id ``file_id``, or ``None``."""
        row = self._conn.execute(
            f"SELECT {_FILE_COLUMNS} FROM files WHERE id = ?", (file_id,)
        ).fetchone()
        return None if row is None else _file_from_row(tuple(row))

    def has_content_hash(self, content_hash: str) -> bool:
        """True when some indexed file has this content hash (copies are keyed by hash)."""
        row = self._conn.execute(
            "SELECT 1 FROM files WHERE hash = ? LIMIT 1", (content_hash,)
        ).fetchone()
        return row is not None

    def update(self, record: FileRecord, *, indexed_at: datetime | None = None) -> None:
        """Overwrite the metadata of an existing file. ``indexed_at`` is kept when ``None``."""
        if record.id is None:
            raise ValueError("update needs a record with a database id")
        indexed_text = None if indexed_at is None else to_db_time(indexed_at)
        cursor = self._conn.execute(
            "UPDATE files SET size = ?, mtime_ns = ?, hash = ?, kind = ?, state = ?, "
            "page_count = ?, indexed_at = COALESCE(?, indexed_at) WHERE id = ?",
            (
                record.size,
                record.mtime_ns,
                record.hash,
                str(record.kind),
                str(record.state),
                record.page_count,
                indexed_text,
                record.id,
            ),
        )
        if cursor.rowcount != 1:
            raise IndexDatabaseError("file to update is not in the index", path=record.path)

    def iter_by_state(
        self, state: FileState, batch_size: int = DEFAULT_BATCH_SIZE
    ) -> Iterator[FileRecord]:
        """Stream the files in ``state`` in id order, ``batch_size`` rows per query."""
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        last_id = 0
        while True:
            rows = self._conn.execute(
                f"SELECT {_FILE_COLUMNS} FROM files WHERE state = ? AND id > ? ORDER BY id LIMIT ?",
                (str(state), last_id, batch_size),
            ).fetchall()
            if not rows:
                return
            for row in rows:
                yield _file_from_row(tuple(row))
            last_id = int(str(rows[-1][0]))

    def delete(self, file_id: int) -> None:
        """Delete a file row; its pages and failure rows are removed by cascade."""
        self._conn.execute("DELETE FROM files WHERE id = ?", (file_id,))

    def iter_by_root(
        self, root_id: int, batch_size: int = DEFAULT_BATCH_SIZE
    ) -> Iterator[FileRecord]:
        """Stream the files of one root in id order, ``batch_size`` rows per query.

        Keyset paging keeps no cursor open between batches, so the caller may update or
        delete rows while iterating.
        """
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        last_id = 0
        while True:
            rows = self._conn.execute(
                f"SELECT {_FILE_COLUMNS} FROM files WHERE root_id = ? AND id > ? "
                "ORDER BY id LIMIT ?",
                (root_id, last_id, batch_size),
            ).fetchall()
            if not rows:
                return
            for row in rows:
                yield _file_from_row(tuple(row))
            last_id = int(str(rows[-1][0]))


class PageRepository:
    """Rows of the ``pages`` table (the FTS tables follow by trigger)."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def replace_pages(self, file_id: int, pages: Iterable[PageRecord]) -> int:
        """Delete the pages of ``file_id`` and insert ``pages``; return how many were inserted.

        ``pages`` may be a generator: rows are streamed into the database, not collected.
        Run inside a transaction so that a failure part-way leaves the old pages in place.
        """
        self._conn.execute("DELETE FROM pages WHERE file_id = ?", (file_id,))
        rows = (
            (
                file_id,
                page.number,
                page.text_original,
                page.text_search,
                page.extra_tokens,
                str(page.source),
                page.ocr_confidence,
            )
            for page in pages
        )
        try:
            cursor = self._conn.executemany(
                "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, "
                "source, ocr_conf) VALUES (?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        except sqlite3.IntegrityError as exc:
            raise IndexDatabaseError("pages conflict with stored rows (duplicate number)") from exc
        return max(cursor.rowcount, 0)

    def iter_pages(self, file_id: int) -> Iterator[PageRecord]:
        """Yield the pages of ``file_id`` in page order."""
        cursor = self._conn.execute(
            f"SELECT {_PAGE_COLUMNS} FROM pages WHERE file_id = ? ORDER BY number", (file_id,)
        )
        for row in cursor:
            yield _page_from_row(tuple(row))

    def get_page(self, file_id: int, number: int) -> PageRecord | None:
        """Return the stored page ``number`` of ``file_id``, or ``None`` (M12-T02)."""
        row = self._conn.execute(
            f"SELECT {_PAGE_COLUMNS} FROM pages WHERE file_id = ? AND number = ?",
            (file_id, number),
        ).fetchone()
        return None if row is None else _page_from_row(tuple(row))

    def upsert_page(self, file_id: int, page: PageRecord) -> None:
        """Insert the page, or overwrite the stored page with the same number (one row per page).

        The FTS triggers follow both paths. Other pages of the file are not touched.
        """
        self._conn.execute(
            "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, "
            "source, ocr_conf) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (file_id, number) DO UPDATE SET text_original = excluded.text_original, "
            "text_search = excluded.text_search, extra_tokens = excluded.extra_tokens, "
            "source = excluded.source, ocr_conf = excluded.ocr_conf",
            (
                file_id,
                page.number,
                page.text_original,
                page.text_search,
                page.extra_tokens,
                str(page.source),
                page.ocr_confidence,
            ),
        )

    def count_pages(self, file_id: int) -> int:
        """Return the number of stored pages of ``file_id``."""
        row = self._conn.execute(
            "SELECT COUNT(*) FROM pages WHERE file_id = ?", (file_id,)
        ).fetchone()
        return int(row[0])


class RemovedFileRepository:
    """Rows of ``removed_files``: text kept so that a moved file can reuse it."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, record: RemovedFileRecord) -> RemovedFileRecord:
        """Store the text of a removed file and return the record with its id set."""
        cursor = self._conn.execute(
            "INSERT INTO removed_files (hash, pages, removed_at) VALUES (?, ?, ?)",
            (record.hash, encode_pages(record.pages), to_db_time(record.removed_at)),
        )
        return replace(record, id=inserted_row_id(cursor))

    def find_latest_by_hash(self, content_hash: str) -> RemovedFileRecord | None:
        """Return the most recently removed copy with this hash, or ``None``."""
        row = self._conn.execute(
            "SELECT id, hash, pages, removed_at FROM removed_files WHERE hash = ? "
            "ORDER BY removed_at DESC, id DESC LIMIT 1",
            (content_hash,),
        ).fetchone()
        if row is None:
            return None
        return RemovedFileRecord(
            id=int(str(row[0])),
            hash=str(row[1]),
            pages=decode_pages(bytes(row[2])),
            removed_at=from_db_time(str(row[3])),
        )

    def purge_before(self, cutoff: datetime) -> int:
        """Delete records removed before ``cutoff``; return how many were deleted."""
        cursor = self._conn.execute(
            "DELETE FROM removed_files WHERE removed_at < ?", (to_db_time(cutoff),)
        )
        return max(cursor.rowcount, 0)
