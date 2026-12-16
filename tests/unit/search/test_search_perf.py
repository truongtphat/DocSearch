"""Search latency on 100k generated pages (M2-T10 done-when). Marked ``slow``.

Pages are written straight into ``index.db`` through the repositories, in batches of files,
without running any extractor. The text is plain lower-case ASCII, so its search form is the
text itself. The expected total is counted while generating, so the timing run also checks
the answer.
"""

from __future__ import annotations

import random
import statistics
import string
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.domain.search_spec import MatchType
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, PageRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import local_ns

FILES = 2000
PAGES_PER_FILE = 50
FILES_PER_TRANSACTION = 200
WORDS_PER_PAGE = 40
VOCABULARY_SIZE = 3000
LATENCY_BUDGET_SECONDS = 0.2
RUNS = 5
ROOT = Path("D:\\Tai lieu")


def _vocabulary(rng: random.Random) -> list[str]:
    """Synthetic words; the two query words are left out so they only appear where injected."""
    words: set[str] = set()
    while len(words) < VOCABULARY_SIZE:
        length = rng.randint(3, 9)
        words.add("".join(rng.choice(string.ascii_lowercase) for _ in range(length)))
    words -= {"hop", "dong"}
    return sorted(words)


def _page_text(rng: random.Random, vocabulary: list[str]) -> str:
    words = [rng.choice(vocabulary) for _ in range(WORDS_PER_PAGE)]
    if rng.random() < 0.1:
        words.insert(rng.randrange(len(words)), "hop")
    if rng.random() < 0.1:
        words.insert(rng.randrange(len(words)), "dong")
    return " ".join(words)


def _pages(rng: random.Random, vocabulary: list[str], matching: list[int]) -> Iterator[PageRecord]:
    for number in range(1, PAGES_PER_FILE + 1):
        text = _page_text(rng, vocabulary)
        words = set(text.split())
        if {"hop", "dong"} <= words:
            matching[0] += 1
        yield PageRecord(
            number=number,
            text_original=text,
            text_search=text,
            source=TextSource.TEXT,
        )


def _fill(conn: IndexConnection) -> int:
    """Insert FILES x PAGES_PER_FILE pages. Returns how many pages contain both query words."""
    rng = random.Random(20260304)
    vocabulary = _vocabulary(rng)
    matching = [0]
    for batch_start in range(0, FILES, FILES_PER_TRANSACTION):
        with UnitOfWork(conn):
            files = FileRepository(conn)
            pages = PageRepository(conn)
            root_id = files.ensure_root(ROOT)
            for index in range(batch_start, batch_start + FILES_PER_TRANSACTION):
                path = ROOT / f"folder{index % 50:02d}" / f"doc{index:05d}.pdf"
                record = files.add(
                    root_id,
                    FileRecord(
                        path=path,
                        size=4096,
                        mtime_ns=local_ns(2024, 1, 1),
                        kind=FileKind.PDF,
                        state=FileState.COMPLETE,
                        page_count=PAGES_PER_FILE,
                    ),
                )
                assert record.id is not None
                pages.replace_pages(record.id, _pages(rng, vocabulary, matching))
    return matching[0]


@pytest.mark.slow
def test_search_stays_under_200_ms_on_100k_pages(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    conn = open_migrated_index(db)
    try:
        expected_total = _fill(conn)
    finally:
        conn.close()
    assert FILES * PAGES_PER_FILE == 100_000
    assert expected_total > 0

    packs = languages.builtin_registry().enabled(("vi", "en"))
    service = SearchService(Settings(), connect=lambda: open_migrated_index(db), packs=packs)
    first = service.search("hop dong", match=MatchType.ALL)
    assert first.total == expected_total

    timings: list[float] = []
    for _ in range(RUNS):
        started = time.perf_counter()
        result = service.search("hop dong", page=1, page_size=10, match=MatchType.ALL)
        timings.append(time.perf_counter() - started)
        assert result.total == expected_total
        assert len(result.hits) == 10

    median = statistics.median(timings)
    assert median < LATENCY_BUDGET_SECONDS, f"median {median:.3f}s over {RUNS} runs"
