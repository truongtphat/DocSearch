"""Synthetic index rows and fake readers for the field pass tests (M15-T07).

Every name, text and path is invented. Files are inserted straight into the tables: the
originals never exist on disk, which is how the tests show that the pass never opens one.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from docsearch.domain.document_fields import (
    DocumentType,
    FieldAnswer,
    FieldState,
    ReadField,
    RecordSource,
)
from docsearch.fields.base import (
    RULES_VERSION,
    DocumentReader,
    DocumentReaderRegistry,
    DocumentText,
)
from docsearch.index.db import IndexConnection
from docsearch.index.field_answers import FieldAnswerRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.services.field_pass import FieldPass, FieldPassCounts
from tests.unit.index.field_support import text_read

ROOT = "Synthetic"
T0 = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
ANSWER_KEY = ("title", 0)


def open_db(tmp_path: Path) -> Path:
    """A migrated index file in ``tmp_path``; returns its path."""
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


def connect_to(db_path: Path) -> Callable[[], IndexConnection]:
    """A factory that opens the index with a fresh connection each call."""

    def connect() -> IndexConnection:
        return open_migrated_index(db_path)

    return connect


def add_file(
    conn: sqlite3.Connection,
    name: str,
    pages: Sequence[str],
    *,
    kind: str = "pdf",
    content_hash: str | None = None,
    state: str = "complete",
    ocr_pages: Sequence[int] = (),
) -> int:
    """Insert a finished file with its pages (numbers from 1); returns the file id.

    The hash defaults to a value derived from the name. ``ocr_pages`` lists the page numbers
    whose text came from OCR.
    """
    return _insert(
        conn,
        f"{ROOT}/{name}",
        (1, 1),
        content_hash or f"hash-{name}",
        kind=kind,
        state=state,
        pages=pages,
        ocr_pages=ocr_pages,
    )


def add_real_file(
    conn: sqlite3.Connection,
    path: Path,
    pages: Sequence[str],
    *,
    kind: str = "pdf",
    ocr_pages: Sequence[int] = (),
) -> int:
    """Insert a finished file that exists at ``path``: its size and mtime are the file's own.

    The field pass compares them with the file before it reads boxes, so it must be real.
    """
    stat = path.stat()
    return _insert(
        conn,
        str(path),
        (stat.st_size, stat.st_mtime_ns),
        f"hash-{path.name}",
        kind=kind,
        state="complete",
        pages=pages,
        ocr_pages=ocr_pages,
    )


def _insert(
    conn: sqlite3.Connection,
    path_text: str,
    stamp: tuple[int, int],
    content_hash: str,
    *,
    kind: str,
    state: str,
    pages: Sequence[str],
    ocr_pages: Sequence[int],
) -> int:
    """Insert one file row and its pages; returns the file id."""
    conn.execute("INSERT OR IGNORE INTO roots (path) VALUES (?)", (ROOT,))
    root = conn.execute("SELECT id FROM roots WHERE path = ?", (ROOT,)).fetchone()
    cursor = conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, hash, kind, state) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (int(str(root[0])), path_text, stamp[0], stamp[1], content_hash, kind, state),
    )
    file_id = int(cursor.lastrowid or 0)
    for number, text in enumerate(pages, start=1):
        source = "ocr" if number in ocr_pages else "text"
        conn.execute(
            "INSERT INTO pages (file_id, number, text_original, text_search, source) "
            "VALUES (?, ?, ?, ?, ?)",
            (file_id, number, text, text, source),
        )
    return file_id


def set_hash(conn: sqlite3.Connection, file_id: int, content_hash: str) -> None:
    """Give the file another content hash (the file changed)."""
    conn.execute("UPDATE files SET hash = ? WHERE id = ?", (content_hash, file_id))


def remove_file(conn: sqlite3.Connection, file_id: int) -> None:
    """Delete the file row (the file left the index)."""
    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))


def read_note(conn: sqlite3.Connection, file_id: int) -> tuple[str, str | None, int] | None:
    """The note of ``file_id`` as (outcome, reason, rules_version), or None."""
    row = conn.execute(
        "SELECT outcome, reason, rules_version FROM field_reads WHERE file_id = ?", (file_id,)
    ).fetchone()
    if row is None:
        return None
    reason = None if row[1] is None else str(row[1])
    return str(row[0]), reason, int(str(row[2]))


def record_count(conn: sqlite3.Connection) -> int:
    """How many document records the index holds."""
    row = conn.execute("SELECT COUNT(*) FROM document_records").fetchone()
    return int(str(row[0]))


def record_hash(conn: sqlite3.Connection, file_id: int) -> str | None:
    """The content hash of the record of ``file_id``, or None when it has none."""
    row = conn.execute(
        "SELECT content_hash FROM document_records WHERE file_id = ?", (file_id,)
    ).fetchone()
    return None if row is None else str(row[0])


def put_answer(conn: sqlite3.Connection, content_hash: str, read_value: str) -> None:
    """Store a confirmed answer for the title of ``content_hash``."""
    FieldAnswerRepository(conn).put(
        content_hash,
        DocumentType.CONTRACT,
        ANSWER_KEY,
        read_value,
        FieldAnswer(FieldState.CONFIRMED, T0),
    )


def answer_count(conn: sqlite3.Connection) -> int:
    """How many answers the index holds."""
    row = conn.execute("SELECT COUNT(*) FROM field_answers").fetchone()
    return int(str(row[0]))


class FakeReader:
    """A reader that claims every document and records what it was given.

    ``fail`` makes every read raise it; ``claim`` False makes it refuse every document.
    ``texts`` and ``sources`` hold the first page text and the source of each document read.
    """

    doc_type = DocumentType.CONTRACT

    def __init__(self, *, fail: BaseException | None = None, claim: bool = True) -> None:
        self._fail = fail
        self._claim = claim
        self.texts: list[str] = []
        self.sources: list[RecordSource] = []
        self.page_counts: list[int] = []
        self.on_read: Callable[[], None] | None = None

    def recognise(self, doc: DocumentText) -> bool:
        return self._claim

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        self.texts.append(doc.pages[0].text if doc.pages else "")
        self.sources.append(doc.source)
        self.page_counts.append(len(doc.pages))
        if self.on_read is not None:
            self.on_read()
        if self._fail is not None:
            raise self._fail
        return (text_read("title", f"Title {len(self.texts)}"),)


class BrokenFor(FakeReader):
    """A reader that raises for the documents whose first page starts with ``Broken``."""

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        if doc.pages and doc.pages[0].text.startswith("Broken"):
            self.texts.append(doc.pages[0].text)
            raise ValueError("synthetic failure")
        return super().read(doc)


def _never() -> bool:
    return False


def run_pass(
    db: Path,
    reader: DocumentReader,
    *,
    should_stop: Callable[[], bool] = _never,
    rules_version: int = RULES_VERSION,
) -> FieldPassCounts:
    registry = DocumentReaderRegistry([reader])
    return FieldPass(
        connect_to(db), registry, should_stop=should_stop, rules_version=rules_version
    ).run()
