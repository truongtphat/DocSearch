"""Shared golden-list harness for the accuracy tests on indexed folders (M2-T13, M4-T06).

A folder is indexed by the real indexing service, its golden queries run through
``SearchService`` and are adapted to the accuracy harness. The text-PDF test and the Word test
both use this module, so the harness is written once. The real-sample helpers read the owner's
folder from ``DOCSEARCH_REAL_DATA`` and skip cleanly when it is not set.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import Completeness
from docsearch.accuracy.runner import SearchFn, SearchRun
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import SearchHit
from docsearch.index.migrate import open_migrated_index
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, SearchMode
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from tests.completeness_support import file_completeness

REAL_ENV = "DOCSEARCH_REAL_DATA"
REAL_GOLDEN = "golden.toml"
REAL_REPORT_DIR = Path(__file__).resolve().parents[2] / "reports" / "real"
INDEXED_SUFFIXES = ("*.pdf", "*.docx", "*.doc")


@dataclass(frozen=True)
class Harness:
    """An indexed folder with its search service, golden queries and file list."""

    root: Path
    service: SearchService
    searcher: SearchFn
    queries: tuple[GoldenQuery, ...]
    files: tuple[str, ...]
    completeness: Completeness


def index_folder(root: Path, db: Path) -> None:
    """Index ``root`` into ``db`` with the real indexing service (pass 1)."""
    service = IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db))
    service.run(RunKind.MANUAL)


def make_searcher(service: SearchService, root: Path) -> SearchFn:
    """Adapt ``SearchService`` to the harness: options become modes and filters, hits become
    locations relative to the set root (``/`` separators)."""

    def search(text: str, options: QueryOptions) -> list[Location]:
        hits = all_hits(service, text, _mode(options), _filters(options, root))
        return [_location(hit, root) for hit in hits]

    return search


def all_hits(
    service: SearchService, text: str, mode: SearchMode, filters: FilterSpec | None
) -> list[SearchHit]:
    """Every hit of a search, walking the result pages until ``total`` is reached."""
    hits: list[SearchHit] = []
    page = 1
    while True:
        result = service.search(
            text, mode=mode, filters=filters, page=page, page_size=MAX_PAGE_SIZE
        )
        hits.extend(result.hits)
        if not result.hits or len(hits) >= result.total:
            return hits
        page += 1


def _mode(options: QueryOptions) -> SearchMode:
    if options.fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if options.exact else SearchMode.NORMAL


def _filters(options: QueryOptions, root: Path) -> FilterSpec | None:
    kinds = (options.kind.value,) if options.kind is not None else ()
    folder = str(root / options.folder) if options.folder else None
    if not kinds and folder is None:
        return None
    return FilterSpec(folder=folder, kinds=kinds)


def _location(hit: SearchHit, root: Path) -> Location:
    relative = Path(hit.file_path).relative_to(root).as_posix()
    return Location(file=relative, page=hit.unit_number)


def list_files(root: Path) -> tuple[str, ...]:
    """Relative, sorted paths of every file the indexer is asked to read under ``root``."""
    found = {
        path.relative_to(root).as_posix()
        for pattern in INDEXED_SUFFIXES
        for path in root.rglob(pattern)
        if path.is_file()
    }
    return tuple(sorted(found))


def build_harness(root: Path, db: Path, queries: Sequence[GoldenQuery]) -> Harness:
    """Index ``root``, then wire the search service, searcher and completeness together."""
    index_folder(root, db)
    service = SearchService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db))
    files = list_files(root)
    return Harness(
        root=root,
        service=service,
        searcher=make_searcher(service, root),
        queries=tuple(queries),
        files=files,
        completeness=file_completeness(root, db, files),
    )


def verdict_summary(run: SearchRun) -> str:
    """Overall measures as text. Numbers only, so it is safe in assertion messages."""
    return f"recall={run.overall.recall} page_accuracy={run.overall.page_accuracy}"


def real_root() -> Path:
    """The owner's sample folder. Skips the test (without any path) when it is not usable."""
    value = os.environ.get(REAL_ENV)
    if not value:
        pytest.skip(f"{REAL_ENV} is not set; owner's samples are not available")
    root = Path(value)
    if not (root / REAL_GOLDEN).is_file():
        pytest.skip(f"{REAL_GOLDEN} is not in {REAL_ENV}")
    return root
