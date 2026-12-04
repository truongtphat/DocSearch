"""Golden list on text PDFs: SearchService scored by the accuracy harness (M2-T13).

Synthetic set A (text PDFs) is indexed by the real indexing service in a temporary folder. The
generated golden list runs through ``SearchService`` and must reach 100% recall and page accuracy
with no silent skips. When the owner's samples are present (``DOCSEARCH_REAL_DATA``), the owner's
golden list runs the same way and the reports go to ``reports/real/`` (git-ignored, D-008).

The harness itself lives in ``golden_support`` and is shared with the Word test (M4-T06).
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions, load_golden
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import Targets, evaluate, run_search
from docsearch.search.query import QueryError
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.pdf_gen import generate_set_a
from tests.accuracy.golden_support import (
    REAL_GOLDEN,
    REAL_REPORT_DIR,
    Harness,
    all_hits,
    build_harness,
    real_root,
    verdict_summary,
)

__all__ = ["Harness", "all_hits", "build_harness"]

SET_DOCUMENTS = 30
REAL_REPORT_NAME = "golden-text"
OCR_TAG = "ocr"
ACCENT_TAG = "accents"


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


def test_generated_list_reaches_full_recall_and_page_accuracy(generated: Harness) -> None:
    run = run_search(generated.queries, generated.searcher)
    verdicts = evaluate(run, None, generated.completeness, Targets())

    assert generated.queries
    assert not run.errors, [error.query_id for error in run.errors]
    assert run.overall.recall == 1.0, verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, verdict_summary(run)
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


@pytest.mark.real_data
def test_owner_golden_list_on_text_pdfs(tmp_path: Path) -> None:
    root = real_root()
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

    assert run.overall.recall == 1.0, verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, verdict_summary(run)
