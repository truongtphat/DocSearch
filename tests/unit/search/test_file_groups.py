"""File-level engine: file order, fuzzy merge, paging, totals, hit caps (M8-T11). Fake store."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import (
    MAX_HITS_PER_FILE,
    FileRank,
    FuzzyCandidate,
    FuzzyTerm,
    MatchScope,
    PageMatch,
)
from docsearch.domain.search_spec import SortOrder
from docsearch.search.engine import run_search
from docsearch.search.file_groups import FileEngineResult, run_file_search
from docsearch.search.fts import MatchPlan
from docsearch.search.query import FilterSpec, QueryError, SearchMode

FILE_A, FILE_B, FILE_C, FILE_D, FILE_E = 1, 2, 3, 4, 5
MATCH = '"hop"'


@dataclass(frozen=True)
class Row:
    """One stored page of the fake index. Exact pages carry a bm25-like rank (lower is better)."""

    page_id: int
    file_id: int
    number: int
    text: str
    exact: bool
    rank: float = 0.0


def _path(file_id: int) -> Path:
    return Path(f"D:\\Tai lieu\\file{file_id}.pdf")


def _match(row: Row, score: float) -> PageMatch:
    return PageMatch(
        file_path=_path(row.file_id),
        kind=FileKind.PDF,
        number=row.number,
        text_original=row.text,
        text_search=row.text,
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=score,
    )


@dataclass
class FakeStore:
    """Holds pages in memory and records the file ids whose pages were read."""

    rows: tuple[Row, ...]
    in_files_calls: list[tuple[int, ...]] = field(default_factory=list)

    def _exact(self) -> list[Row]:
        return [row for row in self.rows if row.exact]

    def _by_id(self) -> dict[int, Row]:
        return {row.page_id: row for row in self.rows}

    def count(self, table: str, match: str, scope: MatchScope) -> int:
        return len(self._exact())

    def fetch(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        *,
        limit: int,
        offset: int,
        order: SortOrder = SortOrder.RELEVANCE,
    ) -> tuple[PageMatch, ...]:
        ordered = sorted(self._exact(), key=lambda row: (row.rank, row.page_id))
        return tuple(_match(row, -row.rank) for row in ordered[offset : offset + limit])

    def count_files(self, table: str, match: str, scope: MatchScope) -> int:
        return len({row.file_id for row in self._exact()})

    def fetch_files(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        *,
        limit: int,
        offset: int,
        order: SortOrder = SortOrder.RELEVANCE,
    ) -> tuple[FileRank, ...]:
        ranked: list[FileRank] = []
        for file_id in sorted({row.file_id for row in self._exact()}):
            rows = [row for row in self._exact() if row.file_id == file_id]
            ranked.append(
                FileRank(
                    file_id=file_id,
                    best_rank=min(row.rank for row in rows),
                    hit_count=len(rows),
                    units=tuple(sorted(row.number for row in rows)),
                )
            )
        ranked.sort(key=lambda item: (item.best_rank, item.file_id))
        return tuple(ranked[offset : offset + limit])

    def fetch_in_files(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        file_ids: list[int],
        *,
        per_file: int,
    ) -> tuple[tuple[int, PageMatch], ...]:
        self.in_files_calls.append(tuple(file_ids))
        pairs: list[tuple[int, PageMatch]] = []
        for file_id in file_ids:
            rows = sorted(
                (row for row in self._exact() if row.file_id == file_id),
                key=lambda row: (row.rank, row.page_id),
            )
            pairs.extend((file_id, _match(row, -row.rank)) for row in rows[:per_file])
        return tuple(pairs)

    def file_ids_with_match(
        self, table: str, match: str, scope: MatchScope, file_ids: list[int]
    ) -> frozenset[int]:
        exact = {row.file_id for row in self._exact()}
        return frozenset(file_id for file_id in file_ids if file_id in exact)

    def page_locations(self, page_ids: list[int]) -> dict[int, tuple[int, int]]:
        by_id = self._by_id()
        return {pid: (by_id[pid].file_id, by_id[pid].number) for pid in page_ids if pid in by_id}

    def fetch_pages(self, page_ids: list[int]) -> tuple[PageMatch, ...]:
        by_id = self._by_id()
        return tuple(_match(by_id[pid], 0.0) for pid in page_ids if pid in by_id)

    def fuzzy_candidates(
        self, match: str, scope: MatchScope, fuzzy: tuple[FuzzyTerm, ...]
    ) -> list[FuzzyCandidate]:
        return [
            FuzzyCandidate(page_id=row.page_id, text_search=row.text, exact=(False,))
            for row in self.rows
            if not row.exact
        ]


def _plan(filters: FilterSpec | None = None) -> MatchPlan:
    term = FuzzyTerm(exact=MATCH, word="hopdong", candidates=("hop",))
    return MatchPlan(
        table="pages_fts",
        match=MATCH,
        filters=filters or FilterSpec(),
        mode=SearchMode.FUZZY,
        fuzzy=(term,),
    )


def _store() -> FakeStore:
    """File A: exact pages 25, 27 and a fuzzy page 30. File B: exact page 3 only.
    File C and D: fuzzy pages only. File E: 25 exact pages, for the hit cap."""
    rows = [
        Row(1, FILE_A, 25, "hop dong a", exact=True, rank=-5.0),
        Row(2, FILE_A, 27, "hop dong hop", exact=True, rank=-9.0),
        Row(3, FILE_B, 3, "hop dong b", exact=True, rank=-7.0),
        Row(4, FILE_C, 4, "hopdonq c", exact=False),
        Row(5, FILE_D, 5, "hopdonq d", exact=False),
        Row(6, FILE_C, 6, "hopdonx c", exact=False),
        Row(7, FILE_A, 30, "hopdonq a", exact=False),
    ]
    rows += [Row(100 + n, FILE_E, n, f"hop e{n}", exact=True, rank=-float(n)) for n in range(1, 26)]
    return FakeStore(rows=tuple(rows))


def _ids(result: FileEngineResult) -> list[int]:
    return [group.file_id for group in result.groups]


def test_exact_files_come_first_then_fuzzy_only_files() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=10)
    assert _ids(result) == [FILE_E, FILE_A, FILE_B, FILE_C, FILE_D]


def test_exact_files_are_ranked_by_their_best_exact_page() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=2)
    assert _ids(result) == [FILE_E, FILE_A]


def test_fuzzy_page_of_an_exact_file_joins_its_group() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=10)
    group_a = next(group for group in result.groups if group.file_id == FILE_A)
    assert group_a.units == (25, 27, 30)
    assert group_a.hit_count == 3
    assert [match.number for match in group_a.matches] == [27, 25, 30]


def test_total_hits_equals_the_per_page_total() -> None:
    store = _store()
    grouped = run_file_search(store, _plan(), page=1, page_size=10)
    per_page = run_search(store, _plan(), page=1, page_size=10)
    assert grouped.total_hits == per_page.total
    assert grouped.total_hits == 28 + 4  # exact: 25 + 2 + 1; fuzzy: four pages


def test_total_files_counts_exact_and_fuzzy_only_files() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=1)
    assert result.total_files == 5
    assert (result.page, result.page_size) == (1, 1)


def test_paging_over_files_is_stable_and_complete() -> None:
    store = _store()
    whole = _ids(run_file_search(store, _plan(), page=1, page_size=10))
    paged: list[int] = []
    for page in range(1, 6):
        paged.extend(_ids(run_file_search(store, _plan(), page=page, page_size=1)))
    assert paged == whole


def test_second_page_continues_with_fuzzy_only_files() -> None:
    result = run_file_search(_store(), _plan(), page=2, page_size=2)
    assert _ids(result) == [FILE_B, FILE_C]


def test_only_the_files_on_the_page_have_their_pages_read() -> None:
    store = _store()
    run_file_search(store, _plan(), page=1, page_size=1)
    assert store.in_files_calls == [(FILE_E,)]


def test_a_file_keeps_at_most_twenty_hits_and_counts_all() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=1)
    group = result.groups[0]
    assert group.file_id == FILE_E
    assert group.hit_count == 25
    assert group.units == tuple(range(1, 26))
    assert len(group.matches) == MAX_HITS_PER_FILE
    # Rank -n is the n-th page, so the best pages are the highest numbers.
    best_first = list(range(25, 25 - MAX_HITS_PER_FILE, -1))
    assert [match.number for match in group.matches] == best_first


def test_best_match_of_a_group_has_the_highest_score() -> None:
    result = run_file_search(_store(), _plan(), page=1, page_size=10)
    for group in result.groups:
        scores = [match.score for match in group.matches]
        assert group.matches[0].score == max(scores)


def test_no_match_gives_no_groups_and_zero_totals() -> None:
    empty = FakeStore(rows=())
    result = run_file_search(empty, _plan(), page=1, page_size=10)
    assert result.groups == ()
    assert (result.total_files, result.total_hits) == (0, 0)


def test_page_past_the_end_is_empty_but_totals_are_kept() -> None:
    result = run_file_search(_store(), _plan(), page=9, page_size=10)
    assert result.groups == ()
    assert result.total_files == 5


@pytest.mark.parametrize(("page", "size"), [(0, 10), (1, 0), (1, 101)])
def test_bad_paging_raises_query_error(page: int, size: int) -> None:
    with pytest.raises(QueryError):
        run_file_search(_store(), _plan(), page=page, page_size=size)
