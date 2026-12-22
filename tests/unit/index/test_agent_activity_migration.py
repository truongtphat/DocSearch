"""Migration 0012 (M14-T17): an index from before it opens, keeps its agents and gets the table."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

from docsearch.domain.agent import AgentClientState
from docsearch.index.agent_repository import AgentClientRepository
from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)

BEFORE_0012: Final = 11
ACTIVITY_COLUMNS: Final = ["id", "at", "client", "tool", "allowed"]


def test_an_index_from_before_0012_keeps_its_clients_and_gains_the_table(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    assert steps[BEFORE_0012].name == "0012_agent_activity.sql"
    conn = connect(db_path)
    try:
        apply_migrations(conn, steps[:BEFORE_0012])
        conn.execute(
            "INSERT INTO agent_clients (name, version_seen, state, text_allowed, first_seen, "
            "approved_at) VALUES (?, ?, ?, 1, ?, ?)",
            (
                "Example Agent",
                "1.0",
                "approved",
                "2026-01-01T00:00:00.000000+00:00",
                "2026-01-02T00:00:00.000000+00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps)
        client = AgentClientRepository(upgraded).get("Example Agent")
        assert client is not None
        assert client.state is AgentClientState.APPROVED
        assert client.text_allowed is True
        columns = [str(row[1]) for row in upgraded.execute("PRAGMA table_info(agent_activity)")]
        assert columns == ACTIVITY_COLUMNS
    finally:
        upgraded.close()


def test_the_activity_table_is_empty_after_the_migration(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    conn = open_migrated_index(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM agent_activity").fetchone()
    finally:
        conn.close()
    assert count is not None
    raw = sqlite3.connect(str(db_path))
    try:
        assert raw.execute("SELECT COUNT(*) FROM agent_activity").fetchone() == (0,)
    finally:
        raw.close()
    assert count == (0,)
