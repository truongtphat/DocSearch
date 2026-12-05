"""Indexer hook: changed, moved and deleted files lose their cached preview (M8-T13).

The writer is a spy, so no rows are written; the index connection is real but empty.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.models import FileRecord
from docsearch.extractors.base import ExtractorRegistry
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.scanning.changes import Changed, Deleted, Moved, New, Observed
from docsearch.scanning.sniff import SniffResult
from docsearch.services.indexing_events import EventHandler
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.indexing_writes import IndexWriter
from docsearch.text import languages

OLD_PATH = Path("archive") / "old-plan.docx"
NEW_PATH = Path("archive") / "new-plan.docx"
ROOT_ID = 1
PAGE_BUILDER = make_page_builder(languages.builtin_registry().enabled(("vi", "en")))


class SpyWriter(IndexWriter):
    """Records which write methods were called; never touches the database."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def write_failure(self, target: object, reason: FailureReason, detail: str) -> None:
        self.calls.append("write_failure")

    def write_moved(self, *args: object, **kwargs: object) -> None:
        self.calls.append("write_moved")

    def write_deleted(self, record: FileRecord) -> None:
        self.calls.append("write_deleted")

    def record_failure(self, *args: object, **kwargs: object) -> None:
        self.calls.append("record_failure")


class Hook:
    """The preview hook: records the paths it is called with; may be told to raise."""

    def __init__(self, error: Exception | None = None) -> None:
        self.paths: list[Path] = []
        self._error = error

    def __call__(self, path: Path) -> None:
        self.paths.append(path)
        if self._error is not None:
            raise self._error


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_migrated_index(tmp_path / "index.db")
    yield connection
    connection.close()


def _record(path: Path, file_id: int = 7) -> FileRecord:
    return FileRecord(
        path=path,
        size=10,
        mtime_ns=20,
        kind=FileKind.DOCX,
        state=FileState.COMPLETE,
        hash="a" * 64,
        id=file_id,
    )


def _observed(path: Path) -> Observed:
    return Observed(path, 11, 21, "b" * 64)


def _handler(conn: IndexConnection, writer: IndexWriter, hook: Hook) -> EventHandler:
    def sniff_docx(path: Path) -> SniffResult:
        return SniffResult(kind=FileKind.DOCX)

    return EventHandler(
        conn,
        writer,
        ExtractorRegistry([]),
        PAGE_BUILDER,
        sniff_docx,
        forget_preview=hook,
    )


def _changed_sniff_failure(path: Path) -> SniffResult:
    return SniffResult(kind=FileKind.UNKNOWN, failure=FailureReason.CORRUPT)


def test_changed_file_forgets_the_old_path(conn: IndexConnection) -> None:
    writer, hook = SpyWriter(), Hook()
    handler = EventHandler(
        conn,
        writer,
        ExtractorRegistry([]),
        PAGE_BUILDER,
        _changed_sniff_failure,
        forget_preview=hook,
    )

    handler.handle(Changed(_record(OLD_PATH), _observed(OLD_PATH)), ROOT_ID)

    assert hook.paths == [OLD_PATH]
    assert writer.calls == ["write_failure"]


def test_moved_file_forgets_the_old_path(conn: IndexConnection) -> None:
    writer, hook = SpyWriter(), Hook()

    _handler(conn, writer, hook).handle(
        Moved(from_record=_record(OLD_PATH), observed=_observed(NEW_PATH)), ROOT_ID
    )

    assert hook.paths == [OLD_PATH]
    assert writer.calls == ["write_moved"]


def test_deleted_file_forgets_its_path(conn: IndexConnection) -> None:
    writer, hook = SpyWriter(), Hook()

    _handler(conn, writer, hook).handle(Deleted(_record(OLD_PATH)), ROOT_ID)

    assert hook.paths == [OLD_PATH]
    assert writer.calls == ["write_deleted"]


def test_new_file_does_not_call_the_hook(conn: IndexConnection) -> None:
    writer, hook = SpyWriter(), Hook()

    _handler(conn, writer, hook).handle(New(_observed(NEW_PATH)), ROOT_ID)

    assert hook.paths == []


def test_hook_failure_does_not_fail_the_deleted_file(
    conn: IndexConnection, caplog: pytest.LogCaptureFixture
) -> None:
    writer = SpyWriter()
    hook = Hook(error=OSError("cache folder is busy"))

    with caplog.at_level(logging.WARNING, logger="docsearch.indexing"):
        _handler(conn, writer, hook).handle(Deleted(_record(OLD_PATH)), ROOT_ID)

    assert writer.calls == ["write_deleted"]
    assert "OSError" in caplog.text
    assert "cache folder is busy" not in caplog.text
    assert str(OLD_PATH) in caplog.text


def test_hook_failure_does_not_fail_the_moved_file(conn: IndexConnection) -> None:
    writer = SpyWriter()
    hook = Hook(error=RuntimeError("boom"))

    _handler(conn, writer, hook).handle(
        Moved(from_record=_record(OLD_PATH), observed=_observed(NEW_PATH)), ROOT_ID
    )

    assert writer.calls == ["write_moved"]
