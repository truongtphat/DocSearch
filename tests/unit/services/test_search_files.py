"""SearchService.search_files on a synthetic index: groups agree with search() (M8-T11)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.models import MAX_HITS_PER_FILE, FileGroup
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import MatchType, QueryError, SearchMode
from docsearch.services.search import FileSearchResult, SearchResult, SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
BIG = Path("D:\\Tai lieu\\2024\\Lon.pdf")
SMALL = Path("D:\\Tai lieu\\2024\\A.pdf")
OTHER = Path("D:\\Tai lieu\\2023\\B.docx")
TYPO = Path("D:\\Khac\\Quet.pdf")
BIG_PAGES = 25
FUZZY_QUERY = "hopdonh"  # one letter away from the OCR typo "hopdonq" on the scanned page


def _seed(folder: Path) -> Path:
    db = folder / "index.db"
    conn: IndexConnection = open_index(folder)
    big_pages = [make_page(n, f"hop dong trang {n}") for n in range(1, BIG_PAGES + 1)]
    add_file(conn, BIG, kind=FileKind.PDF, mtime_ns=local_ns(2024, 2, 1), pages=big_pages)
    add_file(
        conn,
        SMALL,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 3, 1),
        pages=[make_page(25, "hop dong a"), make_page(27, "hop dong b")],
    )
    add_file(
        conn,
        OTHER,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2023, 7, 1),
        pages=[make_page(1, "khong lien quan"), make_page(2, "hop dong cu")],
    )
    add_file(
        conn,
        TYPO,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2022, 1, 1),
        pages=[make_page(4, "hopdonq quet mo")],
    )
    conn.close()
    return db


@pytest.fixture
def service(tmp_path: Path) -> SearchService:
    db = _seed(tmp_path)

    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS)


def _all_files(service: SearchService, text: str, mode: SearchMode) -> FileSearchResult:
    """Every file group, read page by page, with the first page's totals."""
    first = service.search_files(text, mode=mode, page=1, page_size=100, match=MatchType.ALL)
    groups = list(first.groups)
    pages = (first.total_files + 99) // 100
    for page in range(2, pages + 1):
        groups.extend(
            service.search_files(
                text, mode=mode, page=page, page_size=100, match=MatchType.ALL
            ).groups
        )
    return FileSearchResult(
        groups=tuple(groups),
        total_files=first.total_files,
        total_hits=first.total_hits,
        page=1,
        page_size=100,
        elapsed=first.elapsed,
    )


def _all_pages(service: SearchService, text: str, mode: SearchMode) -> SearchResult:
    return service.search(text, mode=mode, page=1, page_size=100, match=MatchType.ALL)


@pytest.mark.parametrize("mode", [SearchMode.NORMAL, SearchMode.FUZZY])
def test_units_of_all_groups_equal_the_per_page_hits(
    service: SearchService, mode: SearchMode
) -> None:
    text = "hop dong" if mode is SearchMode.NORMAL else FUZZY_QUERY
    grouped = _all_files(service, text, mode)
    per_page = _all_pages(service, text, mode)
    from_groups = {(group.file_path, unit) for group in grouped.groups for unit in group.units}
    from_hits = {(hit.file_path, hit.unit_number) for hit in per_page.hits}
    assert from_groups == from_hits
    assert grouped.total_hits == per_page.total


def test_totals_count_files_and_pages(service: SearchService) -> None:
    result = service.search_files("hop dong", page=1, page_size=10)
    assert result.total_files == 3
    assert result.total_hits == BIG_PAGES + 2 + 1


def test_every_group_keeps_between_one_and_twenty_hits_in_unit_order(
    service: SearchService,
) -> None:
    result = _all_files(service, "hop dong", SearchMode.NORMAL)
    assert result.groups
    for group in result.groups:
        assert 1 <= len(group.hits) <= MAX_HITS_PER_FILE
        numbers = [hit.unit_number for hit in group.hits]
        assert numbers == sorted(numbers)
        assert group.best in group.hits


def test_best_hit_has_the_highest_score_of_its_group(service: SearchService) -> None:
    for group in _all_files(service, "hop dong", SearchMode.NORMAL).groups:
        assert group.best.score == max(hit.score for hit in group.hits)
        assert group.score == group.best.score


def test_file_with_many_matching_pages_counts_all_and_keeps_twenty(
    service: SearchService,
) -> None:
    result = service.search_files("hop dong", page=1, page_size=10)
    big = _group_for(result.groups, BIG)
    assert big.hit_count == BIG_PAGES
    assert big.units == tuple(range(1, BIG_PAGES + 1))
    assert len(big.hits) == MAX_HITS_PER_FILE


def test_small_file_lists_both_matching_pages(service: SearchService) -> None:
    group = _group_for(service.search_files("hop dong", page=1, page_size=10).groups, SMALL)
    assert group.units == (25, 27)
    assert group.hit_count == 2
    assert [hit.unit_label for hit in group.hits] == ["page", "page"]


def test_fuzzy_only_file_is_listed_with_its_typo_page(service: SearchService) -> None:
    result = service.search_files(
        FUZZY_QUERY, mode=SearchMode.FUZZY, page=1, page_size=10, match=MatchType.ALL
    )
    assert [group.file_path for group in result.groups] == [TYPO]
    assert result.groups[0].units == (4,)


def test_search_files_uses_the_same_snippets_as_search(service: SearchService) -> None:
    grouped = service.search_files("hop dong", page=1, page_size=10)
    per_page = service.search("hop dong", page=1, page_size=100)
    by_key = {(hit.file_path, hit.unit_number): hit for hit in per_page.hits}
    for group in grouped.groups:
        for hit in group.hits:
            assert hit == by_key[(hit.file_path, hit.unit_number)]


def test_bad_paging_is_rejected_before_the_index_opens(service: SearchService) -> None:
    with pytest.raises(QueryError):
        service.search_files("hop dong", page=0)


def _group_for(groups: tuple[FileGroup, ...], path: Path) -> FileGroup:
    return next(group for group in groups if group.file_path == path)
