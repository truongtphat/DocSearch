"""SearchService end to end on a seeded index: accents, filters, paging, labels, errors (M2-T10)."""

from __future__ import annotations

import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import FilterSpec, MatchType, QueryError, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
F_HD = Path("D:\\Tai lieu\\2024\\Hop dong\\HD_thue_nha_Q7.pdf")
F_MAU = Path("D:\\Tai lieu\\2023\\Phap ly\\Mau_hop_dong.docx")
F_SCAN = Path("D:\\Tai lieu\\2022\\scan_hop_dong.pdf")
F_OLD = Path("D:\\Khac\\a.pdf")
F_NEW = Path("D:\\Khac\\b.pdf")
F_DENSE = Path("D:\\Khac\\dac.pdf")
F_FEE = Path("D:\\Tai lieu\\2024\\phi.pdf")
BODY = "Bên A đồng ý cho Bên B thuê căn nhà theo hợp đồng thuê nhà số 15/2024."


def _seed(folder: Path) -> Path:
    db = folder / "index.db"
    conn = open_index(folder)
    add_file(
        conn,
        F_HD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "Trang dau"), make_page(2, BODY)],
    )
    add_file(
        conn,
        F_MAU,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2023, 7, 1),
        pages=[make_page(1, "MẪU HỢP ĐỒNG THUÊ NHÀ Ở")],
    )
    add_file(
        conn,
        F_SCAN,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2022, 3, 3),
        pages=[make_page(1, "Hop dong thue nha scan", source=TextSource.OCR, confidence=0.91)],
    )
    add_file(
        conn,
        F_OLD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2020, 6, 15, hour=23),
        pages=[make_page(1, "hop dong cu")],
    )
    add_file(
        conn,
        F_NEW,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2020, 6, 16, hour=0),
        pages=[make_page(1, "hop dong moi")],
    )
    add_file(
        conn,
        F_DENSE,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2019, 1, 1),
        pages=[make_page(1, "hop dong hop dong hop dong")],
    )
    add_file(
        conn,
        F_FEE,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 4, 4),
        pages=[make_page(1, "Tong thanh toan 1.500.000 dong cho dich vu")],
    )
    conn.close()
    return db


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return _seed(tmp_path)


def _service(db: Path) -> SearchService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS)


def _files(result_hits: tuple[SearchHit, ...]) -> set[Path]:
    return {hit.file_path for hit in result_hits}


def _marked(hit: SearchHit) -> list[str]:
    return [hit.snippet[start:end] for start, end in hit.highlights]


def _hit_for(hits: tuple[SearchHit, ...], path: Path) -> SearchHit:
    matches = [hit for hit in hits if hit.file_path == path]
    assert len(matches) == 1, f"expected one hit for {path}"
    return matches[0]


def test_accented_query_finds_accented_and_plain_text(db_path: Path) -> None:
    result = _service(db_path).search("hợp đồng")
    assert result.total == 6
    assert _files(result.hits) == {F_HD, F_MAU, F_SCAN, F_OLD, F_NEW, F_DENSE}


def test_plain_ascii_query_finds_the_same_pages(db_path: Path) -> None:
    service = _service(db_path)
    accented = service.search("hợp đồng")
    plain = service.search("hop dong")
    assert plain.total == accented.total
    assert _files(plain.hits) == _files(accented.hits)


def test_nfd_query_finds_the_same_pages_with_the_same_highlights(db_path: Path) -> None:
    service = _service(db_path)
    nfd_query = unicodedata.normalize("NFD", "hợp đồng")
    nfc_hit = _hit_for(service.search("hợp đồng").hits, F_HD)
    nfd_hit = _hit_for(service.search(nfd_query).hits, F_HD)
    assert nfd_hit.snippet == nfc_hit.snippet
    assert nfd_hit.highlights == nfc_hit.highlights


def test_highlights_point_at_the_accented_words_of_the_original(db_path: Path) -> None:
    hit = _hit_for(_service(db_path).search("hợp đồng", match=MatchType.ALL).hits, F_HD)
    assert hit.snippet == BODY
    assert _marked(hit) == ["đồng", "hợp", "đồng"]
    for start, end in hit.highlights:
        assert unicodedata.normalize("NFC", hit.snippet[start:end]) == hit.snippet[start:end]


def test_exact_search_keeps_accents(db_path: Path) -> None:
    service = _service(db_path)
    exact_accented = service.search("hợp đồng", mode=SearchMode.EXACT)
    assert _files(exact_accented.hits) == {F_HD, F_MAU}
    exact_plain = service.search("hop dong", mode=SearchMode.EXACT)
    assert _files(exact_plain.hits) == {F_SCAN, F_OLD, F_NEW, F_DENSE}


def test_exact_highlights_mark_only_the_accented_words(db_path: Path) -> None:
    hit = _hit_for(
        _service(db_path).search("hợp đồng", mode=SearchMode.EXACT, match=MatchType.ALL).hits, F_HD
    )
    assert _marked(hit) == ["đồng", "hợp", "đồng"]


def test_hit_labels_and_text_sources(db_path: Path) -> None:
    service = _service(db_path)
    hits = service.search("hop dong").hits
    pdf_hit = _hit_for(hits, F_HD)
    assert (pdf_hit.unit_label, pdf_hit.unit_number, pdf_hit.kind) == ("page", 2, FileKind.PDF)
    assert pdf_hit.source is TextSource.TEXT
    assert pdf_hit.ocr_confidence is None
    word_hit = _hit_for(hits, F_MAU)
    assert (word_hit.unit_label, word_hit.kind) == ("section", FileKind.DOCX)
    scan_hit = _hit_for(hits, F_SCAN)
    assert scan_hit.source is TextSource.OCR
    assert scan_hit.ocr_confidence == pytest.approx(0.91)


def test_folder_filter_narrows_the_files(db_path: Path) -> None:
    result = _service(db_path).search("hop dong", filters=FilterSpec(folder="D:\\Tai lieu\\2023"))
    assert _files(result.hits) == {F_MAU}


def test_inline_folder_filter_with_quoted_path(db_path: Path) -> None:
    result = _service(db_path).search('hop folder:"D:\\Tai lieu\\2023"')
    assert _files(result.hits) == {F_MAU}


def test_folder_filter_does_not_match_a_sibling_prefix(db_path: Path) -> None:
    result = _service(db_path).search('hop folder:"D:\\Tai"')
    assert result.total == 0


def test_inline_type_filter(db_path: Path) -> None:
    result = _service(db_path).search("hop dong type:docx")
    assert _files(result.hits) == {F_MAU}


def test_date_filter_uses_whole_local_days(db_path: Path) -> None:
    result = _service(db_path).search("hop dong date:2020-06-15")
    assert _files(result.hits) == {F_OLD}


def test_year_filter_uses_the_modified_year(db_path: Path) -> None:
    result = _service(db_path).search("hop dong year:2024")
    assert _files(result.hits) == {F_HD}


def test_ranking_puts_the_densest_page_first(db_path: Path) -> None:
    hits = _service(db_path).search("hop dong").hits
    assert hits[0].file_path == F_DENSE
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True)


def test_pages_of_results_do_not_overlap(db_path: Path) -> None:
    service = _service(db_path)
    first = service.search("hop dong", page=1, page_size=4)
    second = service.search("hop dong", page=2, page_size=4)
    assert first.total == second.total == 6
    assert len(first.hits) == 4
    assert len(second.hits) == 2
    assert not _files(first.hits) & _files(second.hits)
    assert service.search("hop dong", page=3, page_size=4).hits == ()


def test_finance_token_only_match_gives_a_leading_snippet_without_highlight(db_path: Path) -> None:
    result = _service(db_path).search("1500000")
    assert _files(result.hits) == {F_FEE}
    hit = result.hits[0]
    assert hit.highlights == ()
    assert hit.snippet.startswith("Tong thanh toan")


def test_no_matches_gives_zero_total(db_path: Path) -> None:
    result = _service(db_path).search("khongcotunaohet")
    assert (result.total, result.hits) == (0, ())


def test_result_reports_page_and_elapsed_time(db_path: Path) -> None:
    result = _service(db_path).search("hop dong", page=2, page_size=5)
    assert (result.page, result.page_size) == (2, 5)
    assert result.elapsed >= 0.0


@pytest.mark.parametrize(
    ("text", "kwargs"),
    [
        ("   ", {}),
        ("type:docx", {}),
        ("hop dong", {"page": 0}),
        ("hop dong", {"page_size": 0}),
    ],
)
def test_invalid_search_raises_query_error_before_opening_the_index(
    db_path: Path, text: str, kwargs: dict[str, Any]
) -> None:
    opened: list[bool] = []

    def connect() -> IndexConnection:
        opened.append(True)
        return open_migrated_index(db_path)

    service = SearchService(Settings(), connect=connect, packs=PACKS)
    with pytest.raises(QueryError):
        service.search(text, **kwargs)
    assert opened == []


def test_connection_is_closed_after_the_search(db_path: Path) -> None:
    seen: list[IndexConnection] = []

    def connect() -> IndexConnection:
        conn = open_migrated_index(db_path)
        seen.append(conn)
        return conn

    service = SearchService(Settings(), connect=connect, packs=PACKS)
    service.search("hop dong")
    with pytest.raises(sqlite3.ProgrammingError):
        seen[0].execute("SELECT 1")


class _BrokenIndexError(DocSearchError):
    """Stands in for a database that cannot be opened."""


def test_connect_errors_are_not_swallowed() -> None:
    def broken() -> IndexConnection:
        raise _BrokenIndexError("index cannot be opened")

    service = SearchService(Settings(), connect=broken, packs=PACKS)
    with pytest.raises(_BrokenIndexError):
        service.search("hop dong")
