"""SQL of a folder removal (M14-T24): the pending rows and the rows it reads or deletes.

The service decides which rows go (by path, see ``common/folder_match``); this module only
reads them in batches and writes the few changes it needs. Reads are keyset-paged, so no
list of all files is held in memory. Writes are single statements (autocommit) except
:func:`add_pending_removals`, which is one transaction.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

from docsearch.index.control import add_pending_removal
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import DEFAULT_BATCH_SIZE
from docsearch.index.unit_of_work import UnitOfWork


def add_pending_removals(conn: IndexConnection, folders: Iterable[Path]) -> None:
    """Write one pending row per folder in a single short transaction."""
    with UnitOfWork(conn):
        for folder in folders:
            add_pending_removal(conn, str(folder))


def iter_file_rows(
    conn: IndexConnection, batch_size: int = DEFAULT_BATCH_SIZE
) -> Iterator[tuple[int, Path, int]]:
    """Stream ``(file id, path, root id)`` of every file, in id order, ``batch_size`` per query."""
    last_id = 0
    while True:
        rows = conn.execute(
            "SELECT id, path, root_id FROM files WHERE id > ? ORDER BY id LIMIT ?",
            (last_id, batch_size),
        ).fetchall()
        if not rows:
            return
        for row in rows:
            yield int(str(row[0])), Path(str(row[1])), int(str(row[2]))
        last_id = int(str(rows[-1][0]))


def iter_failure_rows(
    conn: IndexConnection, batch_size: int = DEFAULT_BATCH_SIZE
) -> Iterator[tuple[int, Path]]:
    """Stream ``(failure id, path)`` of every failure row, in id order."""
    last_id = 0
    while True:
        rows = conn.execute(
            "SELECT id, path FROM failures WHERE id > ? ORDER BY id LIMIT ?",
            (last_id, batch_size),
        ).fetchall()
        if not rows:
            return
        for row in rows:
            yield int(str(row[0])), Path(str(row[1]))
        last_id = int(str(rows[-1][0]))


def list_root_rows(conn: IndexConnection) -> list[tuple[int, Path]]:
    """Every root row as ``(root id, path)``; the roots are few, so one list is fine."""
    rows = conn.execute("SELECT id, path FROM roots ORDER BY id").fetchall()
    return [(int(str(row[0])), Path(str(row[1]))) for row in rows]


def root_has_files(conn: IndexConnection, root_id: int) -> bool:
    """True when at least one file row still belongs to ``root_id``."""
    row = conn.execute("SELECT 1 FROM files WHERE root_id = ? LIMIT 1", (root_id,)).fetchone()
    return row is not None


def set_file_root(conn: IndexConnection, file_id: int, root_id: int) -> None:
    """Give an existing file row another root (its pages and invoice rows stay)."""
    conn.execute("UPDATE files SET root_id = ? WHERE id = ?", (root_id, file_id))


def delete_failure(conn: IndexConnection, failure_id: int) -> None:
    """Delete one failure row (a path-only failure inside a removed folder)."""
    conn.execute("DELETE FROM failures WHERE id = ?", (failure_id,))


def delete_root(conn: IndexConnection, root_id: int) -> None:
    """Delete a root row. Callers check first that it has no files: they would cascade."""
    conn.execute("DELETE FROM roots WHERE id = ?", (root_id,))
