"""SQL of the search store: match, scope filters, ranking, paging and LIKE escaping (M2-T10)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import MatchScope, PageMatch
from docsearch.index.db import IndexConnection
from docsearch.index.search_queries import SqlMatchStore
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    add_file(
        connection,
        Path("D:\\Tai lieu\\2024\\hop_dong.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "hop dong thue nha"), make_page(2, "khong lien quan")],
    )
    add_file(
        connection,
        Path("D:\\Tai lieu\\Ty%le\\ghi_chu.docx"),
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2020, 5, 5),
        pages=[make_page(1, "hop dong mau")],
    )
    add_file(
        connection,
        Path("D:\\Tai lieu\\Tyxle\\khac.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2021, 5, 5),
        pages=[make_page(1, "hop dong khac", source=TextSource.OCR, confidence=0.8)],
    )
    yield connection
    connection.close()


def _paths(rows: tuple[PageMatch, ...]) -> set[str]:
    return {str(row.file_path) for row in rows}


def test_count_matches_the_fts_expression(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.count("pages_fts", '"hop" AND "dong"', MatchScope()) == 3


def test_exact_table_keeps_accents_out_of_the_match(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.count("pages_exact", '"hop dong"', MatchScope()) == 3
    assert store.count("pages_exact", '"hợp"', MatchScope()) == 0


def test_folder_scope_matches_the_folder_and_below_only(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    rows = store.fetch(
        "pages_fts", '"hop"', MatchScope(folder="D:\\Tai lieu\\2024"), limit=10, offset=0
    )
    assert _paths(rows) == {"D:\\Tai lieu\\2024\\hop_dong.pdf"}


def test_folder_scope_treats_like_wildcards_as_plain_text(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    rows = store.fetch(
        "pages_fts", '"hop"', MatchScope(folder="D:\\Tai lieu\\Ty%le"), limit=10, offset=0
    )
    assert _paths(rows) == {"D:\\Tai lieu\\Ty%le\\ghi_chu.docx"}
    assert store.count("pages_fts", '"hop"', MatchScope(folder="D:\\Tai lieu\\Ty_le")) == 0


def test_folder_scope_does_not_match_a_longer_sibling_name(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.count("pages_fts", '"hop"', MatchScope(folder="D:\\Tai")) == 0


def test_kind_scope_limits_the_file_kinds(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.count("pages_fts", '"hop"', MatchScope(kinds=("docx",))) == 1
    assert store.count("pages_fts", '"hop"', MatchScope(kinds=("pdf", "docx"))) == 3


def test_modified_bounds_are_lower_inclusive_and_upper_exclusive(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    start = local_ns(2021, 1, 1, hour=0)
    end = local_ns(2022, 1, 1, hour=0)
    assert (
        store.count("pages_fts", '"hop"', MatchScope(modified_from_ns=start, modified_to_ns=end))
        == 1
    )
    assert store.count("pages_fts", '"hop"', MatchScope(modified_from_ns=start)) == 2
    assert store.count("pages_fts", '"hop"', MatchScope(modified_to_ns=start)) == 1


def test_fetch_pages_through_results_without_overlap(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    first = store.fetch("pages_fts", '"hop"', MatchScope(), limit=2, offset=0)
    second = store.fetch("pages_fts", '"hop"', MatchScope(), limit=2, offset=2)
    assert len(first) == 2
    assert len(second) == 1
    keys = {(str(row.file_path), row.number) for row in (*first, *second)}
    assert len(keys) == 3


def test_scores_are_positive_and_best_first(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    rows = store.fetch("pages_fts", '"hop"', MatchScope(), limit=10, offset=0)
    scores = [row.score for row in rows]
    assert all(score > 0 for score in scores)
    assert scores == sorted(scores, reverse=True)


def test_ocr_rows_carry_source_and_confidence(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    rows = store.fetch("pages_fts", '"hop"', MatchScope(kinds=("pdf",)), limit=10, offset=0)
    ocr = [row for row in rows if row.source is TextSource.OCR]
    assert len(ocr) == 1
    assert ocr[0].ocr_confidence == pytest.approx(0.8)
    text_rows = [row for row in rows if row.source is TextSource.TEXT]
    assert all(row.ocr_confidence is None for row in text_rows)


def test_unknown_table_is_rejected(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    with pytest.raises(ValueError):
        store.count("files", '"hop"', MatchScope())
    with pytest.raises(ValueError):
        store.fetch("pages", '"hop"', MatchScope(), limit=1, offset=0)
