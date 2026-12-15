"""The ``agent_clients`` table: repository behaviour and the upgrade from version 9 (M12-T01)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.agent import AgentClient, AgentClientState
from docsearch.index.agent_repository import AgentClientRepository
from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)

T0 = datetime(2026, 3, 1, 9, 0, tzinfo=UTC)
T1 = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)
T2 = datetime(2026, 3, 3, 10, 0, tzinfo=UTC)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(tmp_path / "index.db")
    yield db
    db.close()


def _repo(conn: sqlite3.Connection) -> AgentClientRepository:
    return AgentClientRepository(conn)


def test_record_seen_inserts_pending_then_only_updates_the_version(
    conn: sqlite3.Connection,
) -> None:
    repo = _repo(conn)
    first = repo.record_seen("Example Agent", "1.0", T0)
    assert first.state is AgentClientState.PENDING
    assert first.version_seen == "1.0"
    assert first.text_allowed is False
    assert first.first_seen == T0
    assert first.approved_at is None

    repo.approve("Example Agent", allow_text=True, now=T1)
    again = repo.record_seen("Example Agent", "2.0", T2)

    assert again.version_seen == "2.0"
    assert again.state is AgentClientState.APPROVED
    assert again.text_allowed is True
    assert again.first_seen == T0
    assert again.approved_at == T1


def test_get_is_case_insensitive(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)
    repo.record_seen("Example Agent", "1.0", T0)

    found = repo.get("EXAMPLE agent")

    assert found is not None
    assert found.name == "Example Agent"
    assert repo.get("Other Agent") is None


def test_unknown_names_return_false_or_none(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)

    assert repo.approve("Ghost", allow_text=False, now=T0) is False
    assert repo.revoke("Ghost") is False
    assert repo.touch("Ghost", T0) is False
    assert repo.get("Ghost") is None


def test_approve_sets_state_text_and_time(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)
    repo.record_seen("local-helper", "1.0", T0)

    assert repo.approve("local-helper", allow_text=False, now=T1) is True

    client = repo.get("local-helper")
    assert client is not None
    assert client.state is AgentClientState.APPROVED
    assert client.text_allowed is False
    assert client.approved_at == T1


def test_revoke_clears_text_and_keeps_approval_time(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)
    repo.record_seen("local-helper", "1.0", T0)
    repo.approve("local-helper", allow_text=True, now=T1)

    assert repo.revoke("local-helper") is True

    client = repo.get("local-helper")
    assert client is not None
    assert client.state is AgentClientState.REVOKED
    assert client.text_allowed is False
    assert client.approved_at == T1


def test_touch_sets_last_used(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)
    repo.record_seen("local-helper", "1.0", T0)

    assert repo.touch("local-helper", T2) is True

    client = repo.get("local-helper")
    assert client is not None
    assert client.last_used == T2


def test_list_all_orders_pending_approved_revoked_then_name(conn: sqlite3.Connection) -> None:
    repo = _repo(conn)
    for name in ("beta", "Alpha", "gamma", "delta"):
        repo.record_seen(name, "1.0", T0)
    repo.approve("beta", allow_text=False, now=T1)
    repo.approve("Alpha", allow_text=True, now=T1)
    repo.revoke("gamma")

    listed: tuple[AgentClient, ...] = repo.list_all()

    assert [client.name for client in listed] == ["delta", "Alpha", "beta", "gamma"]
    assert [client.state for client in listed] == [
        AgentClientState.PENDING,
        AgentClientState.APPROVED,
        AgentClientState.APPROVED,
        AgentClientState.REVOKED,
    ]


def test_migration_applies_on_top_of_version_nine_and_keeps_saved_searches(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    before = connect(db_path)
    try:
        apply_migrations(before, steps[:9])
        assert current_version(before) == 9
        before.execute(
            "INSERT INTO saved_searches (name, kind, query, mode, filters_json, created_at, "
            "last_used_at) VALUES ('Kept', 'saved', 'Example phrase', 'all', '{}', ?, ?)",
            ("2026-03-01T09:00:00.000000+00:00", "2026-03-01T09:00:00.000000+00:00"),
        )
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps) == 10
        kept = upgraded.execute("SELECT COUNT(*) FROM saved_searches").fetchone()
        assert kept is not None and int(kept[0]) == 1
        repo = AgentClientRepository(upgraded)
        assert repo.record_seen("Example Agent", "1.0", T0).state is AgentClientState.PENDING
    finally:
        upgraded.close()


def test_fresh_database_has_the_agent_table(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'agent_clients'"
    ).fetchone()
    assert row is not None and int(row[0]) == 1
