"""Golden list on text PDFs: SearchService scored by the accuracy harness (M2-T13).

Synthetic set A (text PDFs) is indexed by the real indexing service in a temporary folder. The
generated golden list runs through ``SearchService`` and must reach 100% recall and page accuracy
with no silent skips. When the owner's samples are present (``DOCSEARCH_REAL_DATA``), the owner's
golden list runs the same way and the reports go to ``reports/real/`` (git-ignored, D-008).
"""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions, load_golden
from docsearch.accuracy.metrics import Completeness, completeness
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import SearchFn, SearchRun, Targets, evaluate, run_search
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import SearchHit
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.pdf_gen import generate_set_a

SET_DOCUMENTS = 30
REAL_ENV = "DOCSEARCH_REAL_DATA"
REAL_GOLDEN = "golden.toml"
REAL_REPORT_DIR = Path(__file__).resolve().parents[2] / "reports" / "real"
REAL_REPORT_NAME = "golden-text"
OCR_TAG = "ocr"
ACCENT_TAG = "accents"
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


def file_completeness(root: Path, db: Path, files: Sequence[str]) -> Completeness:
    """Classify each listed file as indexed, failed or silently skipped, from the index."""
    conn = open_migrated_index(db)
    try:
        files_repo = FileRepository(conn)
        failures = FailureRepository(conn)
        indexed = {rel for rel in files if files_repo.get_by_path(root / rel) is not None}
        failed = {rel for rel in files if failures.get(root / rel) is not None}
    finally:
        conn.close()
    return completeness(files, indexed=indexed, failed=failed)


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


def is_text_pdf_query(query: GoldenQuery) -> bool:
    """A query whose expected locations are all PDFs with a text layer (no OCR tag)."""
    return OCR_TAG not in query.tags and all(loc.file.endswith(".pdf") for loc in query.expect)


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Harness:
    """Set A generated once for the module, indexed, with its generated golden list."""
    base = tmp_path_factory.mktemp("golden-text")
    root = base / "set_a"
    generate_set_a(root, count=SET_DOCUMENTS)
    queries = build_golden(root)
    return build_harness(root, base / "index.db", queries)


def _verdict_summary(run: SearchRun) -> str:
    return f"recall={run.overall.recall} page_accuracy={run.overall.page_accuracy}"


def test_generated_list_reaches_full_recall_and_page_accuracy(generated: Harness) -> None:
    run = run_search(generated.queries, generated.searcher)
    verdicts = evaluate(run, None, generated.completeness, Targets())

    assert generated.queries
    assert not run.errors, [error.query_id for error in run.errors]
    assert run.overall.recall == 1.0, _verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, _verdict_summary(run)
    assert run.overall.must_not_violations == 0
    assert generated.completeness.silent_skips == ()
    assert all(verdict.passed for verdict in verdicts), [v.name for v in verdicts]


def test_every_generated_file_is_indexed(generated: Harness) -> None:
    assert generated.completeness.total == len(generated.files) > 0
    assert generated.completeness.indexed == generated.completeness.total
    assert generated.completeness.failed == 0


def test_accented_query_and_its_nfd_form_return_the_same_pages(generated: Harness) -> None:
    query = next(q for q in generated.queries if ACCENT_TAG in q.tags)
    nfd = unicodedata.normalize("NFD", query.query)
    assert nfd != query.query

    composed = generated.searcher(query.query, query.options)
    decomposed = generated.searcher(nfd, query.options)

    assert composed
    assert set(decomposed) == set(composed)


def test_folder_option_limits_results_to_that_folder(generated: Harness) -> None:
    query = next(q for q in generated.queries if "/" in q.expect[0].file)
    expected = query.expect[0]
    folder = expected.file.rsplit("/", 1)[0]

    found = generated.searcher(query.query, QueryOptions(folder=folder))

    assert found
    assert all(loc.file.startswith(folder + "/") for loc in found)
    assert expected in found


def test_query_error_is_recorded_with_zero_recall(generated: Harness) -> None:
    bad = GoldenQuery(
        id="bad-empty-001",
        query="",
        expect=(Location(file="x.pdf", page=1),),
        must_not=(),
        options=QueryOptions(),
        tags=frozenset(),
        author="generated",
    )
    with pytest.raises(QueryError):
        generated.service.search("")

    run = run_search([bad], generated.searcher)

    assert [error.query_id for error in run.errors] == ["bad-empty-001"]
    assert run.errors[0].message == QueryError.__name__
    assert run.scores[0].recall == 0.0


def _real_root() -> Path:
    value = os.environ.get(REAL_ENV)
    if not value:
        pytest.skip(f"{REAL_ENV} is not set; owner's samples are not available")
    root = Path(value)
    if not (root / REAL_GOLDEN).is_file():
        pytest.skip(f"{REAL_GOLDEN} is not in {REAL_ENV}")
    return root


@pytest.mark.real_data
def test_owner_golden_list_on_text_pdfs(tmp_path: Path) -> None:
    root = _real_root()
    queries = [q for q in load_golden(root / REAL_GOLDEN) if is_text_pdf_query(q)]
    assert queries, "the owner's golden list has no text PDF queries"
    harness = build_harness(root, tmp_path / "index.db", queries)

    run = run_search(harness.queries, harness.searcher)
    verdicts = evaluate(run, None, harness.completeness, Targets())
    REAL_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    title = "Golden list on text PDFs (owner's samples)"
    write_json(
        REAL_REPORT_DIR / f"{REAL_REPORT_NAME}.json",
        title=title,
        search=run,
        text=None,
        completeness=harness.completeness,
        verdicts=verdicts,
    )
    write_markdown(
        REAL_REPORT_DIR / f"{REAL_REPORT_NAME}.md",
        title=title,
        search=run,
        text=None,
        completeness=harness.completeness,
        verdicts=verdicts,
    )

    assert run.overall.recall == 1.0, _verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, _verdict_summary(run)
