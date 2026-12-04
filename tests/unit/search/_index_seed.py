"""Seed a synthetic ``index.db`` for search tests (M2-T10). All text here is invented.

Rows go in through the repositories inside a unit of work, the same way the indexing service
writes them. Search forms come from the real normalizer and finance tokenizer of the shipped
language packs, so the tests see what the indexer would store.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, PageRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer

NS_PER_SECOND = 1_000_000_000
ROOT = Path("D:\\Tai lieu")


def open_index(folder: Path) -> IndexConnection:
    """A migrated, empty index in ``folder``."""
    return open_migrated_index(folder / "index.db")


def local_ns(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> int:
    """Local wall-clock time as nanoseconds since the epoch (what ``files.mtime_ns`` holds)."""
    return int(datetime(year, month, day, hour, minute).timestamp()) * NS_PER_SECOND


def make_page(
    number: int,
    text: str,
    *,
    source: TextSource = TextSource.TEXT,
    confidence: float | None = None,
) -> PageRecord:
    """A stored page built the way the indexer builds it: NFC text, search form, tokens."""
    packs = languages.builtin_registry().enabled(("vi", "en"))
    normalizer = Normalizer(packs)
    nfc = normalizer.to_nfc(text)
    search = normalizer.normalize_for_search(nfc)
    extra = FinanceTokenizer(packs).extra_tokens(nfc)
    return PageRecord(
        number=number,
        text_original=nfc,
        text_search=search,
        source=source,
        extra_tokens=extra,
        ocr_confidence=confidence,
    )


def add_file(
    conn: IndexConnection,
    path: Path,
    *,
    kind: FileKind,
    mtime_ns: int,
    pages: list[PageRecord],
    root: Path = ROOT,
) -> int:
    """Insert one complete file and its pages. Returns the file id."""
    with UnitOfWork(conn):
        files = FileRepository(conn)
        root_id = files.ensure_root(root)
        record = files.add(
            root_id,
            FileRecord(
                path=path,
                size=1024,
                mtime_ns=mtime_ns,
                kind=kind,
                state=FileState.COMPLETE,
                page_count=len(pages),
            ),
        )
        assert record.id is not None
        PageRepository(conn).replace_pages(record.id, pages)
        return record.id
