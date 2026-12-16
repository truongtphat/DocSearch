"""Speed of fuzzy search on a synthetic 500-page index (M3-T10).

Each typo query must finish in under one second and find pages. The index is built once per
module; the text is invented (see ``_synthetic_index``).
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from tests.performance._synthetic_index import fill_index

from docsearch.config.settings import Settings
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import MatchType, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages

PACKS = languages.builtin_registry().enabled(("vi", "en"))
TYPO_QUERIES = ("dorg", "thye", "chinx", "quzn", "luonq", "phxn", "tienx")
BUDGET_SECONDS = 1.0


@pytest.fixture(scope="module")
def db_path(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    path = tmp_path_factory.mktemp("fuzzy_speed") / "index.db"
    fill_index(path, steps=4)
    yield path


def test_each_typo_query_finds_pages_within_one_second(db_path: Path) -> None:
    service = SearchService(Settings(), connect=lambda: open_migrated_index(db_path), packs=PACKS)
    slowest = 0.0
    for query in TYPO_QUERIES:
        started = time.perf_counter()
        result = service.search(query, mode=SearchMode.FUZZY, page_size=10, match=MatchType.ALL)
        elapsed = time.perf_counter() - started
        slowest = max(slowest, elapsed)
        assert result.total > 0, query
        assert elapsed < BUDGET_SECONDS, (query, elapsed)
    print(f"\nfuzzy slowest of {len(TYPO_QUERIES)} typo queries: {slowest:.3f} s")
