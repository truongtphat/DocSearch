"""Speed of prefix and contains search on a synthetic 500-page index (M11-T09).

Twenty prefix queries and twenty contains queries are built from the words of the synthetic
pages. Each must find pages, and the 95th percentile of each group must stay under the M2
latency budget (0.2 s). The index is built once per module; the text is invented (see
``_synthetic_index``).
"""

from __future__ import annotations

import random
import statistics
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from tests.performance._synthetic_index import fill_index, page_texts

from docsearch.config.settings import Settings
from docsearch.domain.search_spec import MatchType
from docsearch.index.migrate import open_migrated_index
from docsearch.services.search import SearchService
from docsearch.text import languages

PACKS = languages.builtin_registry().enabled(("vi", "en"))
QUERIES_PER_GROUP = 20
LETTERS = 4
MIN_WORD_LETTERS = 4
P95_BUDGET_SECONDS = 0.2
SEED = 11
MIGRATION_STEPS = 4  # includes the trigram table (0004) that 'contains' reads


@pytest.fixture(scope="module")
def db_path(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    path = tmp_path_factory.mktemp("match_speed") / "index.db"
    fill_index(path, steps=MIGRATION_STEPS)
    yield path


@pytest.fixture(scope="module")
def words() -> list[str]:
    """Distinct words of the synthetic pages long enough for the four-letter queries."""
    found = {word for text in page_texts() for word in text.split()}
    return sorted(word for word in found if len(word) >= MIN_WORD_LETTERS)


def _prefix_query(word: str) -> str:
    return word[:LETTERS]


def _contains_query(word: str) -> str:
    start = (len(word) - LETTERS) // 2
    return word[start : start + LETTERS]


def _timed_queries(service: SearchService, queries: list[str], match: MatchType) -> list[float]:
    """Run each query, check it finds pages, and return the seconds each one took."""
    times: list[float] = []
    for query in queries:
        started = time.perf_counter()
        result = service.search(query, match=match, page_size=10)
        times.append(time.perf_counter() - started)
        assert result.total > 0, (match.value, query)
    return times


def _p95(times: list[float]) -> float:
    return statistics.quantiles(times, n=20)[18]


def _queries(words: list[str], make: Callable[[str], str]) -> list[str]:
    rng = random.Random(SEED)
    return [make(rng.choice(words)) for _ in range(QUERIES_PER_GROUP)]


@pytest.fixture(scope="module")
def service(db_path: Path) -> SearchService:
    return SearchService(Settings(), connect=lambda: open_migrated_index(db_path), packs=PACKS)


def test_prefix_queries_find_pages_within_the_budget(
    service: SearchService, words: list[str]
) -> None:
    times = _timed_queries(service, _queries(words, _prefix_query), MatchType.PREFIX)

    p95 = _p95(times)
    print(f"\nprefix p95 of {QUERIES_PER_GROUP} queries: {p95:.3f} s")
    assert p95 < P95_BUDGET_SECONDS, p95


def test_contains_queries_find_pages_within_the_budget(
    service: SearchService, words: list[str]
) -> None:
    times = _timed_queries(service, _queries(words, _contains_query), MatchType.CONTAINS)

    p95 = _p95(times)
    print(f"\ncontains p95 of {QUERIES_PER_GROUP} queries: {p95:.3f} s")
    assert p95 < P95_BUDGET_SECONDS, p95
