"""File-level SQL of the search store: counts, file ranking, per-file pages (M8-T11)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.models import MatchScope
from docsearch.index.db import IndexConnection
from docsearch.index.search_queries import SqlMatchStore
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

F_A = Path("D:\\Tai lieu\\2024\\A_hop_dong.pdf")
F_B = Path("D:\\Tai lieu\\2024\\B.pdf")
F_C = Path("D:\\Tai lieu\\2023\\C_mau.docx")
F_NONE = Path("D:\\Khac\\D.pdf")


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    # A matches on pages 25 and 27 (27 holds the term twice, so it ranks first).
    add_file(
        connection,
        F_A,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[
            make_page(1, "khong lien quan"),
            make_page(25, "hop dong a"),
            make_page(27, "hop dong hop dong"),
        ],
    )
    add_file(
        connection,
        F_B,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 3, 3),
        pages=[make_page(2, "hop dong b")],
    )
    add_file(
        connection,
        F_C,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2023, 5, 5),
        pages=[make_page(1, "hop dong mau")],
    )
    add_file(
        connection,
        F_NONE,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2021, 5, 5),
        pages=[make_page(1, "khong co tu nay")],
    )
    yield connection
    connection.close()


def _file_ids(conn: IndexConnection) -> dict[Path, int]:
    rows = conn.execute("SELECT id, path FROM files").fetchall()
    return {Path(str(row[1])): int(str(row[0])) for row in rows}


def _page_ids(conn: IndexConnection) -> dict[tuple[int, int], int]:
    """(file id, page number) -> page id, for checking the locations."""
    rows = conn.execute("SELECT id, file_id, number FROM pages").fetchall()
    return {(int(str(row[1])), int(str(row[2]))): int(str(row[0])) for row in rows}


def test_count_files_counts_distinct_files_with_a_match(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.count_files("pages_fts", '"hop"', MatchScope()) == 3


def test_count_files_respects_the_scope(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    scope = MatchScope(folder="D:\\Tai lieu\\2024")
    assert store.count_files("pages_fts", '"hop"', scope) == 2


def test_fetch_files_orders_files_by_their_best_page(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    ranked = store.fetch_files("pages_fts", '"hop"', MatchScope(), limit=10, offset=0)
    pages = store.fetch("pages_fts", '"hop"', MatchScope(), limit=100, offset=0)
    first_seen: list[int] = []
    for page in pages:
        file_id = ids[page.file_path]
        if file_id not in first_seen:
            first_seen.append(file_id)
    assert [row.file_id for row in ranked] == first_seen


def test_fetch_files_reports_all_matching_units_of_a_file(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    rows = {
        row.file_id: row
        for row in store.fetch_files("pages_fts", '"hop"', MatchScope(), limit=10, offset=0)
    }
    row_a = rows[ids[F_A]]
    assert row_a.units == (25, 27)
    assert row_a.hit_count == 2


def test_fetch_files_paging_never_repeats_or_skips(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    whole = store.fetch_files("pages_fts", '"hop"', MatchScope(), limit=10, offset=0)
    one_by_one = tuple(
        store.fetch_files("pages_fts", '"hop"', MatchScope(), limit=1, offset=index)[0]
        for index in range(len(whole))
    )
    assert one_by_one == whole
    assert store.fetch_files("pages_fts", '"hop"', MatchScope(), limit=1, offset=3) == ()


def test_fetch_in_files_keeps_the_best_pages_of_each_file(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    best_of_a = store.fetch_in_files("pages_fts", '"hop"', MatchScope(), [ids[F_A]], per_file=1)
    assert len(best_of_a) == 1
    file_id, match = best_of_a[0]
    assert file_id == ids[F_A]
    assert match.number == 27
    assert match.score > 0.0


def test_fetch_in_files_returns_every_page_when_the_cap_allows(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    pairs = store.fetch_in_files(
        "pages_fts", '"hop"', MatchScope(), [ids[F_A], ids[F_B]], per_file=20
    )
    by_file: dict[int, list[int]] = {}
    for file_id, match in pairs:
        by_file.setdefault(file_id, []).append(match.number)
    assert sorted(by_file[ids[F_A]]) == [25, 27]
    assert by_file[ids[F_B]] == [2]


def test_fetch_in_files_with_no_files_returns_nothing(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    assert store.fetch_in_files("pages_fts", '"hop"', MatchScope(), [], per_file=5) == ()


def test_file_ids_with_match_keeps_only_files_that_match(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    found = store.file_ids_with_match(
        "pages_fts", '"hop"', MatchScope(), [ids[F_NONE], ids[F_B], ids[F_A]]
    )
    assert found == frozenset({ids[F_A], ids[F_B]})


def test_page_locations_give_file_and_unit_number(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    ids = _file_ids(conn)
    pages = _page_ids(conn)
    locations = store.page_locations([pages[(ids[F_A], 25)], pages[(ids[F_B], 2)]])
    assert locations == {
        pages[(ids[F_A], 25)]: (ids[F_A], 25),
        pages[(ids[F_B], 2)]: (ids[F_B], 2),
    }


def test_file_queries_reject_an_unknown_table(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    with pytest.raises(ValueError, match="not a search table"):
        store.count_files("sqlite_master", '"hop"', MatchScope())
