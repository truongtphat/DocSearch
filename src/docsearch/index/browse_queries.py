"""SQL for browse by date, folder and type: files listed when a query has no words (M11-T03, D-080).

A browse returns files, never pages, so no snippet is read. A file is listed only when it has
stored pages: a file that is pending or failed has none, and a search could not find it either.
Rows come newest or oldest first by ``files.mtime_ns``, with the file id as the tie breaker.
Only this module runs browse SQL; values are bound parameters.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import MatchScope
from docsearch.domain.search_spec import BrowsedFile
from docsearch.index.db import IndexConnection
from docsearch.index.scope_sql import scope_sql

_HAS_PAGES = "EXISTS (SELECT 1 FROM pages WHERE pages.file_id = files.id)"
_BROWSE_COLUMNS = "files.id, files.path, files.kind, files.mtime_ns, files.state, files.page_count"


def _browse_where(scope_clause: str) -> str:
    """The WHERE of a browse. ``scope_clause`` starts with ``" AND "`` or is empty."""
    return f"WHERE {_HAS_PAGES}{scope_clause}"


def browse_sql(scope_clause: str, newest_first: bool) -> str:
    """Browse rows of the files with pages inside the scope, one page of them (LIMIT, OFFSET).

    Only ``scope_clause`` comes from the caller, and it is built by ``scope_sql``. The order is
    fixed here: newest first or oldest first, the file id breaks ties.
    """
    direction = "DESC" if newest_first else "ASC"
    return (
        f"SELECT {_BROWSE_COLUMNS} FROM files {_browse_where(scope_clause)} "
        f"ORDER BY files.mtime_ns {direction}, files.id {direction} LIMIT ? OFFSET ?"
    )


def _browsed(row: Sequence[object]) -> BrowsedFile:
    pages = None if row[5] is None else int(str(row[5]))
    return BrowsedFile(
        file_id=int(str(row[0])),
        path=Path(str(row[1])),
        kind=FileKind(str(row[2])),
        mtime_ns=int(str(row[3])),
        state=FileState(str(row[4])),
        page_count=pages,
    )


class SqlBrowseStore:
    """Runs the browse queries on one connection. Implements ``BrowseStore`` (search/browse.py)."""

    def __init__(self, conn: IndexConnection) -> None:
        self._conn = conn

    def count_browse(self, scope: MatchScope) -> int:
        """Number of files with stored pages inside ``scope``."""
        scope_text, scope_params = scope_sql(scope)
        sql = f"SELECT COUNT(*) FROM files {_browse_where(scope_text)}"
        row = self._conn.execute(sql, scope_params).fetchone()
        return int(str(row[0]))

    def fetch_browse(
        self, scope: MatchScope, *, newest_first: bool, limit: int, offset: int
    ) -> tuple[BrowsedFile, ...]:
        """One page of files inside ``scope``, newest (or oldest) first, from ``offset``."""
        scope_text, scope_params = scope_sql(scope)
        sql = browse_sql(scope_text, newest_first)
        rows = self._conn.execute(sql, (*scope_params, limit, offset)).fetchall()
        return tuple(_browsed(row) for row in rows)
