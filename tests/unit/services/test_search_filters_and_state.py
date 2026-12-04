"""Shared filter builder and the per-hit OCR flag used by the GUI (M5-T03)."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, TextSource
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import FilterSpec
from docsearch.services.search import SearchService, build_filters
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
F_WAITING = Path("Archive/scan-waiting.pdf")


def test_no_choice_gives_no_filter() -> None:
    assert build_filters() is None


def test_folder_kinds_and_dates_are_kept_exactly() -> None:
    spec = build_filters(
        folder="Archive",
        kinds=("pdf", "doc"),
        modified_from=date(2024, 1, 1),
        modified_to=date(2024, 3, 31),
    )

    assert spec == FilterSpec(
        folder="Archive",
        kinds=("pdf", "doc"),
        modified_from=date(2024, 1, 1),
        modified_to=date(2024, 3, 31),
    )


def test_a_date_alone_is_a_filter() -> None:
    assert build_filters(modified_to=date(2024, 3, 31)) == FilterSpec(modified_to=date(2024, 3, 31))


@pytest.mark.parametrize(("state", "expected"), [("ocr_pending", True), ("complete", False)])
def test_hit_says_whether_its_file_still_waits_for_ocr(
    tmp_path: Path, state: str, expected: bool
) -> None:
    conn = open_index(tmp_path)
    add_file(
        conn,
        F_WAITING,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "hop dong thue nha", source=TextSource.TEXT)],
    )
    conn.execute("UPDATE files SET state = ?", (state,))
    conn.commit()
    conn.close()

    def connect() -> sqlite3.Connection:
        return open_migrated_index(tmp_path / "index.db")

    service = SearchService(Settings(), connect=connect, packs=PACKS)
    hits = service.search("hop dong").hits

    assert len(hits) == 1
    assert hits[0].needs_ocr is expected
