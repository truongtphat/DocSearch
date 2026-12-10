"""Match types on a seeded index: any, phrase, prefix and contains, grouped and ungrouped (M11-T01).

All pages are invented. Each page is its own file so the file-grouped results are easy to read.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.models import SearchHit
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import MatchType, QueryError, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
F_LEASE = Path("D:\\Tai lieu\\m11\\hop_dong_thue.pdf")
F_PAY = Path("D:\\Tai lieu\\m11\\thanh_toan.pdf")
F_CLOSE = Path("D:\\Tai lieu\\m11\\thanh_ly.pdf")
F_CODE = Path("D:\\Tai lieu\\m11\\ma_hop_dong.pdf")
F_HANDOVER = Path("D:\\Tai lieu\\m11\\bien_ban.pdf")
F_BOTH = Path("D:\\Tai lieu\\m11\\thue_va_ly.pdf")

_PAGES: tuple[tuple[Path, str], ...] = (
    (F_LEASE, "hợp đồng thuê nhà"),
    (F_PAY, "thanh toán tiền thuê"),
    (F_CLOSE, "thanh lý hợp đồng"),
    (F_CODE, "mã HD2024-0015"),
    (F_HANDOVER, "biên bản giao nhận"),
)


def _seed(folder: Path, extra: tuple[tuple[Path, str], ...] = ()) -> Path:
    db = folder / "index.db"
    conn = open_index(folder)
    for index, (path, text) in enumerate((*_PAGES, *extra)):
        add_file(
            conn,
            path,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1 + index),
            pages=[make_page(1, text)],
        )
    conn.close()
    return db


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return _seed(tmp_path)


def _service(db: Path) -> SearchService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS)


def _files(hits: tuple[SearchHit, ...]) -> set[Path]:
    return {hit.file_path for hit in hits}


def _marked(hit: SearchHit) -> list[str]:
    return [hit.snippet[start:end].lower() for start, end in hit.highlights]


def test_any_finds_pages_with_either_word(db: Path) -> None:
    result = _service(db).search("thuê lý", match=MatchType.ANY)
    assert result.total == 3
    assert _files(result.hits) == {F_LEASE, F_PAY, F_CLOSE}


def test_any_ranks_a_page_with_both_words_first(tmp_path: Path) -> None:
    db = _seed(tmp_path, extra=((F_BOTH, "thue va ly"),))
    result = _service(db).search("thuê lý", match=MatchType.ANY)
    assert result.total == 4
    assert result.hits[0].file_path == F_BOTH


def test_default_all_words_needs_every_word(db: Path) -> None:
    result = _service(db).search("thuê lý")
    assert result.total == 0


def test_phrase_finds_only_the_page_with_the_words_in_order(db: Path) -> None:
    result = _service(db).search("hop dong thue", match=MatchType.PHRASE)
    assert result.total == 1
    assert _files(result.hits) == {F_LEASE}


def test_prefix_finds_words_starting_with_the_typed_letters(db: Path) -> None:
    result = _service(db).search("thanh", match=MatchType.PREFIX)
    assert result.total == 2
    assert _files(result.hits) == {F_PAY, F_CLOSE}


def test_prefix_highlights_mark_each_thanh_word(db: Path) -> None:
    result = _service(db).search("thanh", match=MatchType.PREFIX)
    for hit in result.hits:
        assert _marked(hit) == ["thanh"]


def test_contains_finds_a_part_inside_a_word(db: Path) -> None:
    result = _service(db).search("015", match=MatchType.CONTAINS)
    assert result.total == 1
    assert _files(result.hits) == {F_CODE}


def test_default_search_does_not_find_a_part_inside_a_word(db: Path) -> None:
    result = _service(db).search("015")
    assert result.total == 0


def test_contains_highlight_marks_the_word_holding_the_part(db: Path) -> None:
    result = _service(db).search("015", match=MatchType.CONTAINS)
    assert _marked(result.hits[0]) == ["0015"]


def test_contains_full_code_finds_the_code_page(db: Path) -> None:
    result = _service(db).search("0015", match=MatchType.CONTAINS)
    assert _files(result.hits) == {F_CODE}


def test_contains_with_and_without_accents_finds_the_same_pages(db: Path) -> None:
    service = _service(db)
    with_accents = service.search("hợp", match=MatchType.CONTAINS)
    without_accents = service.search("hop", match=MatchType.CONTAINS)
    assert with_accents.total == without_accents.total == 2
    assert _files(with_accents.hits) == _files(without_accents.hits) == {F_LEASE, F_CLOSE}


def test_contains_refuses_a_two_character_text(db: Path) -> None:
    with pytest.raises(QueryError):
        _service(db).search("ho", match=MatchType.CONTAINS)


def test_contains_with_exact_accents_is_refused(db: Path) -> None:
    with pytest.raises(QueryError):
        _service(db).search("hợp", mode=SearchMode.EXACT, match=MatchType.CONTAINS)


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("thuê lý", MatchType.ANY),
        ("hop dong thue", MatchType.PHRASE),
        ("thanh", MatchType.PREFIX),
        ("015", MatchType.CONTAINS),
    ],
)
def test_grouped_results_agree_with_ungrouped_for_each_type(
    db: Path, text: str, match: MatchType
) -> None:
    service = _service(db)
    ungrouped = service.search(text, match=match)
    grouped = service.search_files(text, match=match)
    assert grouped.total_hits == ungrouped.total
    assert grouped.total_files == len(grouped.groups)
    assert sum(group.hit_count for group in grouped.groups) == ungrouped.total
    grouped_files = {group.file_path for group in grouped.groups}
    assert grouped_files == _files(ungrouped.hits)


def test_default_search_files_is_unchanged(db: Path) -> None:
    service = _service(db)
    grouped = service.search_files("hop dong")
    assert grouped.total_hits == service.search("hop dong").total
    assert {group.file_path for group in grouped.groups} == {F_LEASE, F_CLOSE}
