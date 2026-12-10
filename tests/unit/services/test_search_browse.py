"""Browse on a seeded index: a query with filters and no words lists files (M11-T04).

All file names and pages are invented. ``today`` is injected for the quick-period case.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import QueryError
from docsearch.services.search import SearchService, build_filters
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
TODAY = date(2024, 10, 15)
F_JAN = Path("D:\\Tai lieu\\br\\br_thang1.pdf")
F_APR = Path("D:\\Tai lieu\\br\\br_thang4.pdf")
F_DEC = Path("D:\\Tai lieu\\br\\br_thang12.docx")
F_2023 = Path("D:\\Tai lieu\\br\\br_2023.pdf")

_FILES: tuple[tuple[Path, FileKind, int, int], ...] = (
    (F_JAN, FileKind.PDF, 2024, 1),
    (F_APR, FileKind.PDF, 2024, 4),
    (F_DEC, FileKind.DOCX, 2024, 12),
    (F_2023, FileKind.PDF, 2023, 6),
)


def _seed(folder: Path) -> Path:
    db = folder / "index.db"
    conn = open_index(folder)
    for path, kind, year, month in _FILES:
        add_file(
            conn,
            path,
            kind=kind,
            mtime_ns=local_ns(year, month, 5),
            pages=[make_page(1, "noi dung ghi chep")],
        )
    conn.close()
    return db


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return _seed(tmp_path)


def _service(db: Path, today: date = TODAY) -> SearchService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS, today=lambda: today)


def test_is_browse_needs_filters_and_no_words(db: Path) -> None:
    service = _service(db)

    assert service.is_browse("date:2024-Q3") is True
    assert service.is_browse("", filters=build_filters(kinds=["pdf"])) is True
    assert service.is_browse("", period=Period.THIS_YEAR) is True
    assert service.is_browse("hop dong") is False
    assert service.is_browse("") is False


def test_browse_lists_the_year_newest_first(db: Path) -> None:
    result = _service(db).browse("year:2024")

    assert result.total == 3
    assert [file.path for file in result.files] == [F_DEC, F_APR, F_JAN]


def test_browse_oldest_first_reverses_the_order(db: Path) -> None:
    result = _service(db).browse("year:2024", sort=SortOrder.OLDEST)

    assert [file.path for file in result.files] == [F_JAN, F_APR, F_DEC]


def test_browse_second_page_gives_the_rest(db: Path) -> None:
    result = _service(db).browse("year:2024", page=2, page_size=2)

    assert result.total == 3
    assert result.page == 2
    assert [file.path for file in result.files] == [F_JAN]


def test_browse_takes_a_period_as_its_dates(db: Path) -> None:
    result = _service(db).browse("", period=Period.THIS_YEAR)

    assert result.total == 3
    assert F_2023 not in [file.path for file in result.files]


def test_browse_with_words_is_refused(db: Path) -> None:
    with pytest.raises(QueryError, match="a browse takes filters only"):
        _service(db).browse("hop dong year:2024")


def test_browse_without_filters_is_refused(db: Path) -> None:
    with pytest.raises(QueryError, match="nothing to search for"):
        _service(db).browse("")


def test_search_with_only_a_filter_still_raises(db: Path) -> None:
    with pytest.raises(QueryError):
        _service(db).search("", filters=build_filters(kinds=["pdf"]))
