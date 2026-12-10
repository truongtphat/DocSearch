"""CLI and desktop app parity: the search view model and ``docsearch search --json`` return the
same ordered hits for every golden query (M5-T10).

Set A is generated in a temporary folder and indexed once with the real ``index`` command. The
CLI and the view model both read that index through the app-data folder (``DOCSEARCH_DATA_DIR``),
so they search the same database. Every golden query runs through both interfaces; the ordered
``(file, page)`` pairs of the first 100 hits and the totals must be equal.

The generated golden list only has normal searches, so exact and fuzzy cases are made from its
first queries (accented ones for exact). Those cases exist only in this test. The helpers are in
``parity_support`` and are shared with ``test_parity_options``.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery, QueryOptions
from docsearch.config.settings import Settings
from docsearch.search.query import SearchMode
from docsearch.services.search import SearchService
from docsearch_testkit.golden_gen import build_golden
from tests.gui.parity_support import (
    ParityCase,
    World,
    cli_outcome,
    index_set,
    use_index,
    view_model_outcome,
)

pytestmark = pytest.mark.gui

MODE_CASES = 5  # golden queries reused as exact searches and as fuzzy searches
ACCENT_TAG = "accents"


def _mode(options: QueryOptions) -> SearchMode:
    if options.fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if options.exact else SearchMode.NORMAL


def _case_of(query: GoldenQuery) -> ParityCase:
    return ParityCase(
        case_id=query.id,
        text=query.query,
        mode=_mode(query.options),
        kind=query.options.kind,
        folder=query.options.folder,
    )


def build_cases(queries: Sequence[GoldenQuery]) -> tuple[ParityCase, ...]:
    """Every golden query as written, then exact and fuzzy variants of some of them."""
    ordered = sorted(queries, key=lambda query: query.id)
    plain = [_case_of(query) for query in ordered]
    accented = [query for query in ordered if ACCENT_TAG in query.tags]
    exact = [
        replace(_case_of(query), case_id=f"{query.id}-exact", mode=SearchMode.EXACT)
        for query in accented[:MODE_CASES]
    ]
    fuzzy = [
        replace(_case_of(query), case_id=f"{query.id}-fuzzy", mode=SearchMode.FUZZY)
        for query in ordered[:MODE_CASES]
    ]
    typos = [
        replace(
            _case_of(query),
            case_id=f"{query.id}-typo",
            text=_drop_one_mark(query.query),
            mode=SearchMode.FUZZY,
        )
        for query in accented[:MODE_CASES]
    ]
    return tuple(plain + exact + fuzzy + typos)


def _drop_one_mark(text: str) -> str:
    """The query with one diacritic removed from its first accented letter (a typed typo)."""
    decomposed = unicodedata.normalize("NFD", text)
    index = next((i for i, ch in enumerate(decomposed) if unicodedata.category(ch) == "Mn"), None)
    if index is None:
        return text
    return unicodedata.normalize("NFC", decomposed[:index] + decomposed[index + 1 :])


@pytest.fixture(scope="module")
def _indexed(tmp_path_factory: pytest.TempPathFactory) -> World:
    """Set A generated and indexed once for the module, through the CLI ``index`` command."""
    indexed = index_set(tmp_path_factory.mktemp("parity"))
    return World(
        root=indexed.root,
        data_dir=indexed.data_dir,
        cases=build_cases(build_golden(indexed.root)),
    )


@pytest.fixture
def world(_indexed: World, monkeypatch: pytest.MonkeyPatch) -> World:
    """The module's index, with the app-data folder pointed at it for this test."""
    return use_index(_indexed, monkeypatch)


def test_every_golden_query_gives_the_same_ordered_hits_in_cli_and_app(world: World) -> None:
    assert world.cases
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches: list[str] = []
    for case in world.cases:
        cli = cli_outcome(runner, world.root, case)
        app_side = view_model_outcome(service, world.root, case)
        if cli != app_side:
            mismatches.append(case.case_id)
    assert mismatches == [], f"{len(mismatches)} of {len(world.cases)} differ"


FUZZY_MIN_CASES = 3


def test_every_golden_query_gives_the_same_grouped_files_in_cli_and_app(world: World) -> None:
    """Grouped (the default): one row per file, in the same order, with the same totals."""
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches = [
        case.case_id
        for case in world.cases
        if cli_outcome(runner, world.root, case, grouped=True)
        != view_model_outcome(service, world.root, case, grouped=True)
    ]
    assert mismatches == [], f"{len(mismatches)} of {len(world.cases)} grouped cases differ"
    grouped_with_hits = [
        case
        for case in world.cases
        if view_model_outcome(service, world.root, case, grouped=True).total > 0
    ]
    assert len(grouped_with_hits) >= FUZZY_MIN_CASES


def test_fuzzy_queries_give_the_same_ordered_hits_in_cli_and_app(world: World) -> None:
    """The fuzzy mode (the spelling checkbox) gives identical ordered hits in both interfaces."""
    fuzzy = [case for case in world.cases if case.mode is SearchMode.FUZZY]
    assert len(fuzzy) >= FUZZY_MIN_CASES
    assert any(case.case_id.endswith("-typo") for case in fuzzy)
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches = [
        case.case_id
        for case in fuzzy
        if cli_outcome(runner, world.root, case) != view_model_outcome(service, world.root, case)
    ]
    assert mismatches == [], f"{len(mismatches)} of {len(fuzzy)} fuzzy cases differ"


def test_each_mode_has_enough_compared_cases_and_some_return_hits(world: World) -> None:
    service = SearchService(Settings())
    counts = Counter(case.mode for case in world.cases)
    with_hits = Counter(
        case.mode for case in world.cases if view_model_outcome(service, world.root, case).total > 0
    )

    for mode in SearchMode:
        assert counts[mode] >= 3, mode.value
        assert with_hits[mode] >= 3, mode.value
