"""Search options on a seeded index: quick periods, inline dates, sort order and their mix.

All pages are invented and every file is dated locally. ``today`` is injected, so the quick
periods resolve the same way on every run.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_spec import MatchType, Period, SortOrder
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import FilterSpec
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
TODAY = date(2024, 10, 15)
F_JUN = Path("D:\\Tai lieu\\m11\\opt_hop_dong_thang6.pdf")
F_AUG = Path("D:\\Tai lieu\\m11\\opt_hop_dong_thang8.pdf")
F_NOV = Path("D:\\Tai lieu\\m11\\opt_hop_dong_thang11.pdf")
F_OLD = Path("D:\\Tai lieu\\m11\\opt_thue_nha_2023.pdf")
F_REPORT = Path("D:\\Tai lieu\\m11\\opt_bao_cao.pdf")

_FILES: tuple[tuple[Path, int, int, str], ...] = (
    (F_JUN, 2024, 6, "hop dong thue kho"),
    (F_AUG, 2024, 8, "hop dong mua ban"),
    (F_NOV, 2024, 11, "hop dong dich vu"),
    (F_OLD, 2023, 3, "thue nha cu"),
    (F_REPORT, 2024, 9, "bao cao quy"),
)


def _seed(folder: Path) -> Path:
    db = folder / "index.db"
    conn = open_index(folder)
    for path, year, month, text in _FILES:
        add_file(
            conn,
            path,
            kind=FileKind.PDF,
            mtime_ns=local_ns(year, month, 10),
            pages=[make_page(1, text)],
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


def _hit_files(hits: tuple[SearchHit, ...]) -> list[Path]:
    return [hit.file_path for hit in hits]


def _group_files(groups: tuple[FileGroup, ...]) -> list[Path]:
    return [group.file_path for group in groups]


def test_period_sets_the_dates(db: Path) -> None:
    result = _service(db).search("hop dong", period=Period.LAST_QUARTER)

    assert _hit_files(result.hits) == [F_AUG]


def test_inline_date_wins_over_period(db: Path) -> None:
    result = _service(db).search("hop dong date:2024-06", period=Period.LAST_QUARTER)

    assert _hit_files(result.hits) == [F_JUN]


def test_period_none_never_calls_today(db: Path) -> None:
    def today_must_not_be_read() -> date:
        raise RuntimeError("today was read without a period")

    service = SearchService(
        Settings(),
        connect=lambda: open_migrated_index(db),
        packs=PACKS,
        today=today_must_not_be_read,
    )

    result = service.search("hop dong")

    assert result.total == 3


def test_sort_newest_and_oldest(db: Path) -> None:
    service = _service(db)

    newest = service.search("hop dong", sort=SortOrder.NEWEST)
    oldest = service.search("hop dong", sort=SortOrder.OLDEST)
    newest_groups = service.search_files("hop dong", sort=SortOrder.NEWEST)
    oldest_groups = service.search_files("hop dong", sort=SortOrder.OLDEST)

    assert _hit_files(newest.hits) == [F_NOV, F_AUG, F_JUN]
    assert _hit_files(oldest.hits) == [F_JUN, F_AUG, F_NOV]
    assert _group_files(newest_groups.groups) == [F_NOV, F_AUG, F_JUN]
    assert _group_files(oldest_groups.groups) == [F_JUN, F_AUG, F_NOV]


def test_relevance_equals_a_call_without_sort(db: Path) -> None:
    service = _service(db)

    with_sort = service.search("hop dong", sort=SortOrder.RELEVANCE)
    without_sort = service.search("hop dong")

    assert with_sort.hits == without_sort.hits


def test_match_sort_period_together(db: Path) -> None:
    result = _service(db).search(
        "hop thue",
        match=MatchType.ANY,
        sort=SortOrder.NEWEST,
        period=Period.THIS_YEAR,
    )

    assert _hit_files(result.hits) == [F_NOV, F_AUG, F_JUN]


def test_search_result_carries_the_filters_used(db: Path) -> None:
    result = _service(db).search("hop dong", period=Period.LAST_QUARTER)

    assert result.filters == FilterSpec(
        modified_from=date(2024, 7, 1), modified_to=date(2024, 9, 30)
    )


def test_file_search_result_carries_the_filters_used(db: Path) -> None:
    result = _service(db).search_files("hop dong", period=Period.LAST_QUARTER)

    assert result.filters == FilterSpec(
        modified_from=date(2024, 7, 1), modified_to=date(2024, 9, 30)
    )
