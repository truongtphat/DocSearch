"""Performance smoke test for indexing and search on a 5,000-file nested tree (M2-T14).

The slow test generates ``BULK_COUNT`` synthetic PDFs, indexes them, re-runs the index on the
unchanged tree and times searches. It asserts the budgets of the plan: peak RSS below 1.5 GB,
an unchanged re-run under 30 s, search p95 under 0.2 s. The fast tests check the generator and
the helpers the slow test depends on. Nothing here reads a real document.
"""

from __future__ import annotations

import math
import threading
import time
import unicodedata
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from types import TracebackType

import psutil
import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.migrate import open_migrated_index
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from docsearch_testkit.bulk_tree import (
    MIN_COUNT,
    generate_bulk_tree,
    relative_path,
    token_for,
)

BULK_COUNT = 5000
PEAK_RSS_LIMIT_BYTES = int(1.5 * 1024**3)
RERUN_LIMIT_SECONDS = 30.0
SEARCH_P95_LIMIT_SECONDS = 0.2
SEARCH_ROUNDS = 4
RSS_SAMPLE_SECONDS = 0.02
P95 = 95
WINDOWS_PATH_LIMIT = 260
SAMPLE_INDICES = (0, 1, 7, 999, 4321, BULK_COUNT - 1)


class PeakRss:
    """Context manager that samples the process resident set size in a background thread."""

    def __init__(self, interval: float = RSS_SAMPLE_SECONDS) -> None:
        self._process = psutil.Process()
        self._interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self.peak = 0

    def __enter__(self) -> PeakRss:
        self.peak = self._current()
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join()
        self.peak = max(self.peak, self._current())

    def _current(self) -> int:
        rss: int = self._process.memory_info().rss
        return rss

    def _sample(self) -> None:
        while not self._stop.wait(self._interval):
            self.peak = max(self.peak, self._current())


def percentile(samples: Sequence[float], pct: int) -> float:
    """Nearest-rank percentile of ``samples`` (``pct`` in 1..100)."""
    if not samples:
        raise ValueError("no samples")
    if not 1 <= pct <= 100:
        raise ValueError(f"percentile must be in 1..100, got {pct}")
    ordered = sorted(samples)
    rank = math.ceil(pct / 100 * len(ordered))
    return ordered[rank - 1]


def dir_bytes(db: Path) -> int:
    """Size of the index file and its WAL/shared-memory side files, in bytes."""
    total = 0
    for name in (db.name, f"{db.name}-wal", f"{db.name}-shm"):
        side = db.with_name(name)
        if side.exists():
            total += side.stat().st_size
    return total


def search_queries() -> list[tuple[str, PurePosixPath]]:
    """Rare-token queries; each token occurs in exactly one file, the file named here."""
    return [(token_for(index), relative_path(index)) for index in SAMPLE_INDICES]


def _index_service(root: Path, db: Path) -> IndexingService:
    settings = Settings(roots=(root,))
    return IndexingService(settings, connect=lambda: open_migrated_index(db))


def _search_service(db: Path) -> SearchService:
    settings = Settings()
    return SearchService(settings, connect=lambda: open_migrated_index(db))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "bulk"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


def test_generator_writes_requested_number_of_pdfs(root: Path) -> None:
    written = generate_bulk_tree(root, count=12)

    pdfs = sorted(root.rglob("*.pdf"))
    assert written == 12
    assert len(pdfs) == 12
    assert all(p.read_bytes().startswith(b"%PDF") for p in pdfs)


def test_generator_rejects_count_below_minimum(root: Path) -> None:
    with pytest.raises(ValueError, match="count must be at least"):
        generate_bulk_tree(root, count=MIN_COUNT - 1)


def test_relative_paths_are_unique_nested_nfc_and_within_windows_limit() -> None:
    paths = [relative_path(index) for index in range(BULK_COUNT)]

    assert len({p.as_posix() for p in paths}) == BULK_COUNT
    assert max(len(p.parts) for p in paths) >= 6
    for path in paths:
        text = path.as_posix()
        assert unicodedata.is_normalized("NFC", text)
        assert len(text) < WINDOWS_PATH_LIMIT


def test_tokens_are_unique_ascii_and_one_per_file() -> None:
    tokens = [token_for(index) for index in range(BULK_COUNT)]

    assert len(set(tokens)) == BULK_COUNT
    assert all(token.isascii() and token.isalnum() for token in tokens)


def test_percentile_uses_nearest_rank() -> None:
    samples = [float(value) for value in range(1, 21)]

    assert percentile(samples, P95) == 19.0
    assert percentile(samples, 100) == 20.0
    assert percentile([0.5], P95) == 0.5


def test_percentile_rejects_empty_and_out_of_range_input() -> None:
    with pytest.raises(ValueError, match="no samples"):
        percentile([], P95)
    with pytest.raises(ValueError, match="percentile must be"):
        percentile([1.0], 0)


def test_peak_rss_sampler_records_a_positive_peak() -> None:
    with PeakRss(interval=0.005) as sampler:
        _ballast = bytearray(8 * 1024 * 1024)
        time.sleep(0.02)

    assert sampler.peak > 0


def test_vietnamese_query_matches_in_nfc_and_nfd_forms(root: Path, db: Path) -> None:
    generate_bulk_tree(root, count=12)
    _index_service(root, db).run(RunKind.MANUAL)
    search = _search_service(db)
    nfc = unicodedata.normalize("NFC", "Hợp đồng")
    nfd = unicodedata.normalize("NFD", "Hợp đồng")

    by_nfc = search.search(nfc)
    by_nfd = search.search(nfd)

    assert nfc != nfd
    assert by_nfc.total == 12
    assert by_nfd.total == by_nfc.total
    assert {h.file_path for h in by_nfd.hits} == {h.file_path for h in by_nfc.hits}


@pytest.mark.slow
def test_five_thousand_file_tree_meets_budgets(root: Path, db: Path) -> None:
    generate_bulk_tree(root, count=BULK_COUNT)

    started = time.perf_counter()
    with PeakRss() as sampler:
        first = _index_service(root, db).run(RunKind.MANUAL)
    index_seconds = time.perf_counter() - started
    assert first.new == BULK_COUNT
    assert first.failed == 0

    started = time.perf_counter()
    rerun: RunSummary = _index_service(root, db).run(RunKind.MANUAL)
    rerun_seconds = time.perf_counter() - started
    assert (rerun.new, rerun.changed, rerun.failed) == (0, 0, 0)

    search = _search_service(db)
    latencies: list[float] = []
    for _ in range(SEARCH_ROUNDS):
        for token, expected in search_queries():
            started = time.perf_counter()
            result = search.search(token)
            latencies.append(time.perf_counter() - started)
            assert result.total == 1
            assert result.hits[0].file_path.name == expected.name

    db_size = dir_bytes(db)
    search_p95 = percentile(latencies, P95)
    print(
        f"\nPERF files={BULK_COUNT} index_s={index_seconds:.1f} "
        f"peak_rss_mb={sampler.peak / 1024**2:.0f} db_mb={db_size / 1024**2:.1f} "
        f"rerun_s={rerun_seconds:.2f} search_p95_s={search_p95:.4f}"
    )
    assert sampler.peak < PEAK_RSS_LIMIT_BYTES
    assert rerun_seconds < RERUN_LIMIT_SECONDS
    assert search_p95 < SEARCH_P95_LIMIT_SECONDS
