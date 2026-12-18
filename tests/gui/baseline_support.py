"""Shared fixtures and helpers of the feature baseline (M14-T23).

The baseline modules import the fixtures below, so set A is generated and indexed once per module
with the real ``index`` command, and each test points the app-data folder at that index.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery
from docsearch.config.settings import Settings
from docsearch.search.query import SearchMode
from docsearch_testkit.golden_gen import build_golden
from tests.gui.baseline_locators import locate
from tests.gui.parity_support import ParityCase, World, index_set, use_index, view_model_outcome

SearchService = locate("search_service")


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> World:
    """Set A generated and indexed once for this module (the real ``index`` command)."""
    return index_set(tmp_path_factory.mktemp("baseline_set_a"))


@pytest.fixture(scope="module")
def golden(world: World) -> tuple[GoldenQuery, ...]:
    """The golden queries of set A, by id."""
    return tuple(sorted(build_golden(world.root), key=lambda query: query.id))


@pytest.fixture
def indexed(world: World, monkeypatch: pytest.MonkeyPatch) -> World:
    """The module's index, with the app-data folder pointed at it for this test."""
    return use_index(world, monkeypatch)


def plain_case(query: GoldenQuery) -> ParityCase:
    """A golden query as a normal search with no folder and no type."""
    return ParityCase(
        case_id=f"baseline-{query.id}",
        text=query.query,
        mode=SearchMode.NORMAL,
        kind=None,
        folder=None,
    )


def first_hit_case(golden: tuple[GoldenQuery, ...], root: Path) -> ParityCase:
    """The first golden query (by id) that finds hits through the search service."""
    service = SearchService(Settings())
    for query in golden:
        case = plain_case(query)
        if view_model_outcome(service, root, case).total > 0:
            return case
    raise AssertionError("no golden query finds a hit in set A")
