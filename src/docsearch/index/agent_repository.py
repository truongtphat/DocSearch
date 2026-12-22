"""SQL for the ``agent_clients`` table (migration 0010, M12-T01) and ``agent_activity``
(migration 0012, M14-T17).

Every statement that touches these tables lives here. Methods take and return domain
values. Writes run on the open transaction of their connection (:class:`UnitOfWork` opens it).
Names are matched case-insensitively through the column collation. Nothing here logs.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from docsearch.domain.agent import ACTIVITY_LIMIT, AgentCall, AgentClient, AgentClientState
from docsearch.index.codec import from_db_time, to_db_time
from docsearch.index.db import IndexDatabaseError

_COLUMNS = "name, version_seen, state, text_allowed, first_seen, approved_at, last_used"
# Pending first, then approved, then revoked; inside a state by name.
_ORDER = (
    "ORDER BY CASE state WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, "
    "name COLLATE NOCASE"
)


def _optional_time(value: object) -> datetime | None:
    return None if value is None else from_db_time(str(value))


def _client_from_row(row: Sequence[object]) -> AgentClient:
    return AgentClient(
        name=str(row[0]),
        version_seen=str(row[1]),
        state=AgentClientState(str(row[2])),
        text_allowed=int(str(row[3])) == 1,
        first_seen=from_db_time(str(row[4])),
        approved_at=_optional_time(row[5]),
        last_used=_optional_time(row[6]),
    )


class AgentClientRepository:
    """Rows of ``agent_clients``. Runs on the connection's open transaction."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self, name: str) -> AgentClient | None:
        """The client named ``name`` (case-insensitive), or None."""
        row = self._conn.execute(
            f"SELECT {_COLUMNS} FROM agent_clients WHERE name = ?", (name,)
        ).fetchone()
        return None if row is None else _client_from_row(tuple(row))

    def record_seen(self, name: str, version: str, now: datetime) -> AgentClient:
        """Insert a new client as pending, or update only the version of a known one."""
        existing = self.get(name)
        if existing is None:
            self._conn.execute(
                "INSERT INTO agent_clients (name, version_seen, state, text_allowed, first_seen) "
                "VALUES (?, ?, ?, 0, ?)",
                (name, version, str(AgentClientState.PENDING), to_db_time(now)),
            )
        else:
            self._conn.execute(
                "UPDATE agent_clients SET version_seen = ? WHERE name = ?", (version, name)
            )
        row = self.get(name)
        if row is None:
            raise IndexDatabaseError("agent client row missing after write")
        return row

    def approve(self, name: str, *, allow_text: bool, now: datetime) -> bool:
        """Set the client approved, with or without text; False when no row has ``name``."""
        cursor = self._conn.execute(
            "UPDATE agent_clients SET state = ?, text_allowed = ?, approved_at = ? WHERE name = ?",
            (str(AgentClientState.APPROVED), int(allow_text), to_db_time(now), name),
        )
        return cursor.rowcount == 1

    def revoke(self, name: str) -> bool:
        """Set the client revoked and clear its text access; False when no row has ``name``."""
        cursor = self._conn.execute(
            "UPDATE agent_clients SET state = ?, text_allowed = 0 WHERE name = ?",
            (str(AgentClientState.REVOKED), name),
        )
        return cursor.rowcount == 1

    def remove_text(self, name: str) -> bool:
        """Clear the text access of an approved client; False when ``name`` is not approved."""
        cursor = self._conn.execute(
            "UPDATE agent_clients SET text_allowed = 0 WHERE name = ? AND state = ?",
            (name, str(AgentClientState.APPROVED)),
        )
        return cursor.rowcount == 1

    def touch(self, name: str, now: datetime) -> bool:
        """Set ``last_used`` to ``now``; False when no row has ``name``."""
        cursor = self._conn.execute(
            "UPDATE agent_clients SET last_used = ? WHERE name = ?", (to_db_time(now), name)
        )
        return cursor.rowcount == 1

    def list_all(self) -> tuple[AgentClient, ...]:
        """All clients: pending first, then approved, then revoked; each group by name."""
        rows = self._conn.execute(f"SELECT {_COLUMNS} FROM agent_clients {_ORDER}").fetchall()
        return tuple(_client_from_row(tuple(row)) for row in rows)


class AgentActivityRepository:
    """Rows of ``agent_activity``. ``add`` keeps only the newest ``ACTIVITY_LIMIT`` rows."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, call: AgentCall) -> None:
        """Record one call and drop the rows older than the newest ``ACTIVITY_LIMIT``."""
        self._conn.execute(
            "INSERT INTO agent_activity (at, client, tool, allowed) VALUES (?, ?, ?, ?)",
            (to_db_time(call.at), call.client, call.tool, int(call.allowed)),
        )
        self._conn.execute(
            "DELETE FROM agent_activity WHERE id NOT IN "
            "(SELECT id FROM agent_activity ORDER BY id DESC LIMIT ?)",
            (ACTIVITY_LIMIT,),
        )

    def newest(self, limit: int) -> tuple[AgentCall, ...]:
        """The newest ``limit`` calls, newest first."""
        rows = self._conn.execute(
            "SELECT at, client, tool, allowed FROM agent_activity ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return tuple(
            AgentCall(
                at=from_db_time(str(row[0])),
                client=str(row[1]),
                tool=str(row[2]),
                allowed=int(str(row[3])) == 1,
            )
            for row in rows
        )
