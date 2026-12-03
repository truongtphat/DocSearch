"""Forward-only schema migrations for ``index.db``, tracked by ``PRAGMA user_version``.

Migration files are ``NNNN_<name>.sql`` in ``index/migrations/``. Versions must be
1..N with no gaps or duplicates. Each migration runs in its own transaction together
with the ``user_version`` update, so a failed migration leaves the database unchanged.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.index.db import IndexDatabaseError, connect

MIGRATIONS_DIR = Path(__file__).with_name("migrations")
_FILE_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


class MigrationError(IndexDatabaseError):
    """A migration file is malformed, fails to apply, or the database is from a newer version."""


@dataclass(frozen=True)
class Migration:
    """One schema step. ``sql`` must not contain transaction statements (BEGIN/COMMIT)."""

    version: int
    name: str
    sql: str


def discover_migrations(directory: Path = MIGRATIONS_DIR) -> tuple[Migration, ...]:
    """Read every ``NNNN_<name>.sql`` file in ``directory``, ordered by version."""
    found: list[Migration] = []
    for entry in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.match(entry.name)
        if match is None:
            raise MigrationError(f"bad migration file name: {entry.name}")
        found.append(Migration(int(match.group(1)), entry.name, entry.read_text(encoding="utf-8")))
    validate_sequence(found)
    return tuple(found)


def validate_sequence(migrations: Sequence[Migration]) -> None:
    """Raise :class:`MigrationError` unless versions are exactly 1..N in order."""
    versions = [migration.version for migration in migrations]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError("migration versions must be 1..N without gaps or duplicates")


def current_version(conn: sqlite3.Connection) -> int:
    """Return the schema version stored in ``PRAGMA user_version``."""
    row = conn.execute("PRAGMA user_version").fetchone()
    return int(row[0])


def apply_migrations(conn: sqlite3.Connection, migrations: Sequence[Migration]) -> int:
    """Apply every migration newer than the database's version; return the final version.

    Re-running on an up-to-date database changes nothing. A database whose version is
    newer than the newest known migration is refused rather than guessed at.
    """
    validate_sequence(migrations)
    current = current_version(conn)
    if current > len(migrations):
        raise MigrationError("index database was written by a newer DocSearch version")
    for migration in migrations:
        if migration.version > current:
            _apply_one(conn, migration)
    return current_version(conn)


def _apply_one(conn: sqlite3.Connection, migration: Migration) -> None:
    script = f"BEGIN;\n{migration.sql}\nPRAGMA user_version = {migration.version};\nCOMMIT;"
    try:
        conn.executescript(script)
    except sqlite3.Error as exc:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise MigrationError(f"migration {migration.name} failed") from exc


def open_migrated_index(
    path: Path, migrations: Sequence[Migration] | None = None
) -> sqlite3.Connection:
    """Open ``path`` with the standard pragmas and bring its schema up to date."""
    steps = discover_migrations() if migrations is None else migrations
    conn = connect(path)
    try:
        apply_migrations(conn, steps)
    except MigrationError:
        conn.close()
        raise
    return conn
