"""SQL for the ``saved_searches`` table (migration 0006, M5-T06).

Every statement that touches ``saved_searches`` lives here. Methods take and return domain
values; the filters are encoded with :mod:`docsearch.index.codec`. Writes run on the open
transaction of their connection (:class:`UnitOfWork` opens it). Queries are never logged.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import FilterSpec, SearchMode
from docsearch.index.codec import (
    decode_filters,
    encode_filters,
    from_db_time,
    inserted_row_id,
    to_db_time,
)

_COLUMNS = "id, name, kind, query, mode, filters_json, created_at, last_used_at"
# Saved searches are listed by name; recent ones by the newest use first.
_ORDER_SAVED = "ORDER BY name COLLATE NOCASE, id"
_ORDER_RECENT = "ORDER BY last_used_at DESC, id DESC"


def _search_from_row(row: Sequence[object]) -> SavedSearch:
    return SavedSearch(
        id=int(str(row[0])),
        name=str(row[1]),
        kind=SavedSearchKind(str(row[2])),
        query=str(row[3]),
        mode=SearchMode(str(row[4])),
        filters=decode_filters(str(row[5])),
        created_at=from_db_time(str(row[6])),
        last_used_at=from_db_time(str(row[7])),
    )


class SavedSearchRepository:
    """Rows of ``saved_searches``. Runs on the connection's open transaction."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def insert(
        self,
        kind: SavedSearchKind,
        *,
        name: str,
        query: str,
        mode: SearchMode,
        filters: FilterSpec,
        now: datetime,
    ) -> int:
        """Insert a search used at ``now`` and return its id."""
        stamp = to_db_time(now)
        cursor = self._conn.execute(
            "INSERT INTO saved_searches (name, kind, query, mode, filters_json, created_at, "
            "last_used_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, str(kind), query, str(mode), encode_filters(filters), stamp, stamp),
        )
        return inserted_row_id(cursor)

    def find_recent(self, query: str, mode: SearchMode, filters: FilterSpec) -> int | None:
        """Id of the recent search with exactly this query, mode and filters, or ``None``."""
        row = self._conn.execute(
            "SELECT id FROM saved_searches WHERE kind = ? AND query = ? AND mode = ? "
            "AND filters_json = ? ORDER BY id LIMIT 1",
            (str(SavedSearchKind.RECENT), query, str(mode), encode_filters(filters)),
        ).fetchone()
        return None if row is None else int(str(row[0]))

    def touch(self, row_id: int, now: datetime) -> bool:
        """Set ``last_used_at`` to ``now``; False when no row has ``row_id``."""
        cursor = self._conn.execute(
            "UPDATE saved_searches SET last_used_at = ? WHERE id = ?", (to_db_time(now), row_id)
        )
        return cursor.rowcount == 1

    def rename(self, row_id: int, name: str) -> bool:
        """Set the name of a row; False when no row has ``row_id``."""
        cursor = self._conn.execute(
            "UPDATE saved_searches SET name = ? WHERE id = ?", (name, row_id)
        )
        return cursor.rowcount == 1

    def delete(self, row_id: int) -> bool:
        """Delete a row; False when no row has ``row_id``."""
        cursor = self._conn.execute("DELETE FROM saved_searches WHERE id = ?", (row_id,))
        return cursor.rowcount == 1

    def keep_newest_recent(self, keep: int) -> None:
        """Delete every recent search except the ``keep`` most recently used."""
        self._conn.execute(
            "DELETE FROM saved_searches WHERE kind = ? AND id NOT IN ("
            f"SELECT id FROM saved_searches WHERE kind = ? {_ORDER_RECENT} LIMIT ?)",
            (str(SavedSearchKind.RECENT), str(SavedSearchKind.RECENT), keep),
        )

    def list_by_kind(self, kind: SavedSearchKind) -> tuple[SavedSearch, ...]:
        """All rows of ``kind`` in display order."""
        order = _ORDER_SAVED if kind is SavedSearchKind.SAVED else _ORDER_RECENT
        rows = self._conn.execute(
            f"SELECT {_COLUMNS} FROM saved_searches WHERE kind = ? {order}", (str(kind),)
        ).fetchall()
        return tuple(_search_from_row(tuple(row)) for row in rows)
