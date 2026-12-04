"""A file added while the app was closed is indexed by the next start-up pass (M6-T01).

The daemon runs with a real ``IndexingService`` on a folder of synthetic PDFs and a real index
database in ``tmp_path``. Only the sleep is faked: it stops the loop on its first idle.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.bookkeeping import RunRepository
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.daemon import DaemonConfig, IndexerDaemon, request_stop
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from tests.integration.indexing_support import write_pdf

FIRST_TEXT = "harbor ledger opening balance"
LATER_TEXT = "lighthouse manifest arrived later"


class NoOcr:
    """Pass 2 stand-in: the test documents have a text layer, so there is nothing to read."""

    def run(self) -> object:
        return None


class StopOnFirstIdle:
    """Sleep stand-in: asks the daemon to stop as soon as it goes idle."""

    def __init__(self, connect: Callable[[], IndexConnection]) -> None:
        self._connect = connect

    def __call__(self, seconds: float) -> None:
        conn = self._connect()
        try:
            request_stop(conn)
        finally:
            conn.close()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


def _connect_to(db: Path) -> Callable[[], IndexConnection]:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return connect


def _start_daemon(root: Path, db: Path, *, first_kind: RunKind | None) -> None:
    """One daemon run: its first pass (or none), then an idle that stops it."""
    settings = Settings(roots=(root,))
    connect = _connect_to(db)
    daemon = IndexerDaemon(
        indexing=IndexingService(
            settings,
            connect=connect,
            registry=ExtractorRegistry([PdfExtractor()]),
        ),
        ocr_pass=NoOcr,
        connect=connect,
        roots=(root,),
        sleep=StopOnFirstIdle(connect),
        config=DaemonConfig(idle_seconds=1.0),
        first_kind=first_kind,
    )
    daemon.run()


def _hit_names(root: Path, db: Path, text: str) -> set[str]:
    search = SearchService(Settings(roots=(root,)), connect=_connect_to(db))
    return {hit.file_path.name for hit in search.search(text).hits}


def _latest_run_kind(db: Path) -> RunKind | None:
    conn = open_migrated_index(db)
    try:
        latest = RunRepository(conn).latest()
    finally:
        conn.close()
    return None if latest is None else latest.kind


def test_file_added_while_closed_is_searchable_after_the_next_start(root: Path, db: Path) -> None:
    write_pdf(root / "first.pdf", [FIRST_TEXT])
    _start_daemon(root, db, first_kind=RunKind.STARTUP)
    assert _hit_names(root, db, FIRST_TEXT) == {"first.pdf"}

    # The app is closed here; the file arrives while nothing indexes.
    write_pdf(root / "later.pdf", [LATER_TEXT])
    assert _hit_names(root, db, LATER_TEXT) == set()

    _start_daemon(root, db, first_kind=RunKind.STARTUP)

    assert _hit_names(root, db, LATER_TEXT) == {"later.pdf"}
    assert _latest_run_kind(db) is RunKind.STARTUP


def test_with_the_start_up_check_off_the_added_file_waits_for_a_later_pass(
    root: Path, db: Path
) -> None:
    write_pdf(root / "first.pdf", [FIRST_TEXT])
    _start_daemon(root, db, first_kind=RunKind.STARTUP)

    write_pdf(root / "later.pdf", [LATER_TEXT])
    _start_daemon(root, db, first_kind=None)

    assert _hit_names(root, db, LATER_TEXT) == set()
    assert _latest_run_kind(db) is RunKind.STARTUP  # the start with the check off ran no scan
