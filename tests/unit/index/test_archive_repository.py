"""The ``archive_extractions`` table: repository behaviour and the upgrade from v6 (M9-T08)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.archives import ArchiveRecord, ArchiveState
from docsearch.domain.enums import FailureReason
from docsearch.index.archive_repository import ArchiveExtractionRepository
from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)
T1 = datetime(2026, 1, 11, 9, 30, tzinfo=UTC)
ARCHIVE = Path("C:/Contracts/2026/bundle.zip")
TARGET = Path("C:/Contracts/2026/bundle")
HASH_A = "a" * 64
HASH_B = "b" * 64


def _done(path: Path = ARCHIVE, digest: str = HASH_A, files: int = 3) -> ArchiveRecord:
    return ArchiveRecord(
        archive_path=path,
        size=2048,
        mtime_ns=1_700_000_000_000_000_000,
        hash=digest,
        target_path=path.parent / path.stem,
        state=ArchiveState.DONE,
        reason=None,
        files=files,
        bytes=9000,
        updated_at=T0,
    )


def _failed(path: Path, reason: FailureReason) -> ArchiveRecord:
    return ArchiveRecord(
        archive_path=path,
        size=512,
        mtime_ns=5,
        hash=None,
        target_path=path.parent / path.stem,
        state=ArchiveState.FAILED,
        reason=reason,
        files=0,
        bytes=0,
        updated_at=T0,
    )


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connection = open_migrated_index(tmp_path / "index.db")
    yield connection
    connection.close()


def test_get_of_an_unknown_archive_is_none(conn: sqlite3.Connection) -> None:
    assert ArchiveExtractionRepository(conn).get(ARCHIVE) is None


def test_upsert_inserts_and_get_returns_the_same_record(conn: sqlite3.Connection) -> None:
    repo = ArchiveExtractionRepository(conn)
    record = _done()

    repo.upsert(record)

    assert repo.get(ARCHIVE) == record


def test_upsert_of_the_same_path_replaces_the_row(conn: sqlite3.Connection) -> None:
    repo = ArchiveExtractionRepository(conn)
    repo.upsert(_failed(ARCHIVE, FailureReason.ARCHIVE_ENCRYPTED))

    repo.upsert(_done(digest=HASH_B, files=7))

    stored = repo.get(ARCHIVE)
    assert stored is not None
    assert stored.state is ArchiveState.DONE
    assert stored.reason is None
    assert stored.hash == HASH_B
    assert stored.files == 7
    count = conn.execute("SELECT COUNT(*) FROM archive_extractions").fetchone()
    assert count is not None and int(count[0]) == 1


def test_failed_record_keeps_its_reason_and_has_no_hash(conn: sqlite3.Connection) -> None:
    repo = ArchiveExtractionRepository(conn)
    repo.upsert(_failed(ARCHIVE, FailureReason.ARCHIVE_UNSAFE_PATH))

    stored = repo.get(ARCHIVE)

    assert stored is not None
    assert stored.hash is None
    assert stored.reason is FailureReason.ARCHIVE_UNSAFE_PATH
    assert stored.updated_at == T0


def test_counts_by_state_counts_each_state(conn: sqlite3.Connection) -> None:
    repo = ArchiveExtractionRepository(conn)
    assert repo.counts_by_state() == {ArchiveState.DONE: 0, ArchiveState.FAILED: 0}

    repo.upsert(_done(Path("C:/a/one.zip")))
    repo.upsert(_done(Path("C:/a/two.zip")))
    repo.upsert(_failed(Path("C:/a/three.zip"), FailureReason.ARCHIVE_CORRUPT))

    assert repo.counts_by_state() == {ArchiveState.DONE: 2, ArchiveState.FAILED: 1}


def test_database_at_version_six_upgrades_and_keeps_its_data(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    before = connect(db_path)
    try:
        apply_migrations(before, steps[:6])
        assert current_version(before) == 6
        before.execute("INSERT INTO roots (path) VALUES ('Contracts')")
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps) == 10
        roots = upgraded.execute("SELECT COUNT(*) FROM roots").fetchone()
        assert roots is not None and int(roots[0]) == 1
        ArchiveExtractionRepository(upgraded).upsert(_done())
        assert ArchiveExtractionRepository(upgraded).get(ARCHIVE) is not None
    finally:
        upgraded.close()
