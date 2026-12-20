"""Type counts of the search chips (M14-T08): bucket to kinds, the Advanced panel's boxes, the count
queries, and the rule that a superseded count is dropped. No Qt: these are view-model tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.models import CorpusCounts
from docsearch.gui.viewmodels.search_contract import SearchRequest
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.type_counts import (
    TypeBucket,
    TypeCounts,
    buckets_of,
    count_types,
    kinds_of,
    panel_kinds,
)
from docsearch.search.query import FilterSpec, SearchMode
from docsearch.services.search import FileSearchResult, SearchResult
from tests.gui.search_fakes import DeferredRunner, FakeStatusSource, english_catalog

FOLDER = Path("Contracts")
COUNTS_BY_KINDS: dict[tuple[str, ...], int] = {
    (): 9,
    ("pdf",): 4,
    ("doc", "docx"): 3,
    ("xlsx",): 2,
}


@dataclass
class CountingBackend:
    """Answers ``search_files`` with the totals of each kind set; records the filters it got.

    The page's own search returns no hits: only the counts matter here.
    """

    fail: bool = False
    seen: list[tuple[str, SearchMode, tuple[str, ...], FilterSpec | None]] = field(
        default_factory=list
    )

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = 1,
        **kwargs: Any,
    ) -> FileSearchResult:
        kinds = () if filters is None else tuple(sorted(filters.kinds))
        self.seen.append((text, mode, kinds, filters))
        if self.fail:
            raise DocSearchError("count failed")
        total = COUNTS_BY_KINDS[kinds]
        return FileSearchResult(
            groups=(),
            total_files=total,
            total_hits=total,
            page=page,
            page_size=page_size,
            elapsed=0.0,
        )

    def search(self, text: str, **kwargs: Any) -> SearchResult:
        """The page's own search: no hits, so only the counts are under test."""
        return SearchResult(hits=(), total=0, page=1, page_size=1, elapsed=0.0)

    def is_browse(self, text: str, **kwargs: Any) -> bool:
        return False

    def browse_hits(self, text: str, **kwargs: Any) -> SearchResult:
        return SearchResult(hits=(), total=0, page=1, page_size=1, elapsed=0.0)

    def corpus_counts(self) -> CorpusCounts:
        return CorpusCounts(files=0, pages=0)


def test_each_chip_names_its_file_kinds() -> None:
    assert kinds_of({TypeBucket.ALL}) == frozenset()
    assert kinds_of({TypeBucket.PDF}) == frozenset({FileKind.PDF})
    assert kinds_of({TypeBucket.WORD}) == frozenset({FileKind.DOCX, FileKind.DOC})
    assert kinds_of({TypeBucket.EXCEL}) == frozenset({FileKind.XLSX})
    assert kinds_of({TypeBucket.PDF, TypeBucket.EXCEL}) == frozenset({FileKind.PDF, FileKind.XLSX})


@pytest.mark.parametrize(
    ("kinds", "expected"),
    [
        (frozenset(), frozenset({TypeBucket.ALL})),
        (frozenset({FileKind.PDF}), frozenset({TypeBucket.PDF})),
        (frozenset({FileKind.DOC}), frozenset({TypeBucket.WORD})),
        (frozenset({FileKind.PDF, FileKind.XLSX}), frozenset({TypeBucket.PDF, TypeBucket.EXCEL})),
    ],
)
def test_kinds_map_back_to_the_chips_they_show(
    kinds: frozenset[FileKind], expected: frozenset[TypeBucket]
) -> None:
    assert buckets_of(kinds) == expected


def test_the_panel_boxes_keep_a_kind_the_chips_chose() -> None:
    kinds = frozenset({FileKind.XLSX, FileKind.PDF})
    assert panel_kinds(kinds, pdf=False, word=True) == frozenset(
        {FileKind.XLSX, FileKind.DOCX, FileKind.DOC}
    )
    assert panel_kinds(frozenset({FileKind.XLSX}), pdf=False, word=False) == frozenset(
        {FileKind.XLSX}
    )
    assert panel_kinds(frozenset(), pdf=True, word=True) == frozenset(
        {FileKind.PDF, FileKind.DOCX, FileKind.DOC}
    )


def test_each_bucket_reads_its_own_count() -> None:
    counts = TypeCounts(total=9, pdf=4, word=3, excel=2)
    assert [counts.of(bucket) for bucket in TypeBucket] == [9, 4, 3, 2]


def test_count_types_asks_one_count_per_bucket_and_keeps_the_other_options() -> None:
    backend = CountingBackend()
    filters = FilterSpec(folder=str(FOLDER), kinds=("xlsx",))
    request = SearchRequest(text="hop dong", mode=SearchMode.EXACT, filters=filters)
    counts = count_types(backend, request)
    assert counts == TypeCounts(total=9, pdf=4, word=3, excel=2)
    assert [kinds for _text, _mode, kinds, _filters in backend.seen] == [
        (),
        ("pdf",),
        ("doc", "docx"),
        ("xlsx",),
    ]
    for text, mode, _kinds, seen in backend.seen:
        assert text == "hop dong"
        assert mode is SearchMode.EXACT
        assert seen is not None and seen.folder == str(FOLDER)


def test_a_failing_count_gives_no_counts_instead_of_a_wrong_one() -> None:
    request = SearchRequest(text="hop dong", mode=SearchMode.NORMAL, filters=None)
    assert count_types(CountingBackend(fail=True), request) is None


def _view_model(runner: DeferredRunner, *, counts_enabled: bool = True) -> SearchViewModel:
    return SearchViewModel(
        service=CountingBackend(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=runner,
        counts_enabled=counts_enabled,
    )


def test_a_superseded_search_and_its_counts_are_dropped() -> None:
    runner = DeferredRunner()
    search = _view_model(runner)
    search.set_query("first")
    search.run()
    search.set_query("second")
    search.run()  # the newer search starts before the older one's job arrives
    runner.run_at(0)  # "first" with its counts: superseded, so nothing is shown
    assert search.type_counts is None
    runner.run_at(0)  # "second" with its counts
    assert search.type_counts == TypeCounts(total=9, pdf=4, word=3, excel=2)


def test_the_counts_ride_on_the_first_page_job_not_a_second_one() -> None:
    runner = DeferredRunner()
    search = _view_model(runner)
    search.set_query("hop dong")
    search.run()
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert runner.jobs == []
    assert search.type_counts == TypeCounts(total=9, pdf=4, word=3, excel=2)


def test_no_count_runs_for_a_browse_or_when_counts_are_off() -> None:
    runner = DeferredRunner()
    search = _view_model(runner)
    search.set_folder(FOLDER)
    search.run()  # a browse: no words, so no counts
    while runner.jobs:
        runner.run_at(0)
    assert search.type_counts is None
    off_runner = DeferredRunner()
    off = _view_model(off_runner, counts_enabled=False)
    off.set_query("hop dong")
    off.run()
    while off_runner.jobs:
        off_runner.run_at(0)
    assert off.type_counts is None
