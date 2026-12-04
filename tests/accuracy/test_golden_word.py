"""Golden list on the owner's Word files (.docx, .doc) through SearchService (M4-T06).

The owner's golden list is filtered to queries whose expected files are all Word files. They run
through the same harness as the text test over the whole real folder and must reach recall 1.0
and page accuracy 1.0 with no must-not hits. Every Word file under the root must be indexed or
recorded as failed. Without ``DOCSEARCH_REAL_DATA`` the tests skip. Failure messages carry query
ids and counts only; the reports in ``reports/real/`` (git-ignored) hold aggregates only.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, QueryOptions, load_golden
from docsearch.accuracy.metrics import Completeness
from docsearch.accuracy.runner import SearchRun, Targets, Verdict, evaluate, run_search
from tests.accuracy.golden_support import (
    REAL_ENV,
    REAL_GOLDEN,
    REAL_REPORT_DIR,
    build_harness,
    real_root,
    verdict_summary,
)
from tests.completeness_support import file_completeness

REAL_REPORT_NAME = "golden-word"
REPORT_TITLE = "Golden list on Word files (owner's samples)"
WORD_SUFFIXES = (".docx", ".doc")
NO_WORD_QUERIES = "no Word queries in golden.toml"


@dataclass(frozen=True)
class OwnerWordRun:
    """The owner's Word queries run once: scores, completeness of Word files, verdicts."""

    run: SearchRun
    completeness: Completeness
    verdicts: tuple[Verdict, ...]


@dataclass(frozen=True)
class WordSummary:
    """Aggregate numbers for the report. No paths, no query text, no document text."""

    queries: int
    recall: float
    precision: float
    page_accuracy: float
    must_not_violations: int
    failed_queries: int
    seconds: float
    files: int
    indexed: int
    recorded_failed: int
    silent_skips: int
    verdicts: tuple[Verdict, ...]


def is_word_file(relative: str) -> bool:
    """True for a ``.docx`` or ``.doc`` path (any letter case)."""
    return relative.lower().endswith(WORD_SUFFIXES)


def is_word_query(query: GoldenQuery) -> bool:
    """A query with at least one expected location, all of them Word files (any tags)."""
    return bool(query.expect) and all(is_word_file(loc.file) for loc in query.expect)


def word_files(files: Sequence[str]) -> tuple[str, ...]:
    """The Word files among ``files``, in the same order."""
    return tuple(name for name in files if is_word_file(name))


def owner_word_queries(root: Path) -> list[GoldenQuery]:
    """The Word queries of the golden list in ``root`` (empty when there are none)."""
    return [q for q in load_golden(root / REAL_GOLDEN) if is_word_query(q)]


def failing_ids(run: SearchRun) -> tuple[str, ...]:
    """Ids of the queries that missed an expected location or hit a must-not location."""
    return tuple(
        score.query_id
        for score in run.scores
        if score.recall < 1.0 or score.page_accuracy < 1.0 or score.must_not_violations > 0
    )


def summarise(owner: OwnerWordRun) -> WordSummary:
    """Reduce a run to aggregate numbers for the report."""
    overall = owner.run.overall
    completeness = owner.completeness
    return WordSummary(
        queries=overall.count,
        recall=overall.recall,
        precision=overall.precision,
        page_accuracy=overall.page_accuracy,
        must_not_violations=overall.must_not_violations,
        failed_queries=len(failing_ids(owner.run)),
        seconds=round(owner.run.seconds, 3),
        files=completeness.total,
        indexed=completeness.indexed,
        recorded_failed=completeness.failed,
        silent_skips=len(completeness.silent_skips),
        verdicts=owner.verdicts,
    )


def write_reports(summary: WordSummary) -> None:
    """Write ``golden-word.json`` and ``golden-word.md`` into ``reports/real/``."""
    REAL_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    body = json.dumps(asdict(summary), ensure_ascii=False, indent=2, sort_keys=True)
    json_path = REAL_REPORT_DIR / f"{REAL_REPORT_NAME}.json"
    json_path.write_text(body + "\n", encoding="utf-8", newline="\n")
    md_path = REAL_REPORT_DIR / f"{REAL_REPORT_NAME}.md"
    md_path.write_text(_markdown(summary), encoding="utf-8", newline="\n")


def _markdown(summary: WordSummary) -> str:
    lines = [
        f"# {REPORT_TITLE}",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Queries | {summary.queries} |",
        f"| Recall | {summary.recall:.4f} |",
        f"| Precision | {summary.precision:.4f} |",
        f"| Page accuracy | {summary.page_accuracy:.4f} |",
        f"| Must-not hits | {summary.must_not_violations} |",
        f"| Failed queries | {summary.failed_queries} |",
        f"| Seconds | {summary.seconds:.3f} |",
        f"| Word files | {summary.files} |",
        f"| Indexed | {summary.indexed} |",
        f"| Recorded as failed | {summary.recorded_failed} |",
        f"| Silent skips | {summary.silent_skips} |",
        "",
        "| Verdict | Value | Target | Result |",
        "| --- | --- | --- | --- |",
    ]
    for verdict in summary.verdicts:
        result = "pass" if verdict.passed else "FAIL"
        lines.append(f"| {verdict.name} | {verdict.value:g} | {verdict.target} | {result} |")
    return "\n".join(lines) + "\n"


@pytest.fixture(scope="module")
def owner_word(tmp_path_factory: pytest.TempPathFactory) -> OwnerWordRun:
    """Index the owner's folder once, run the Word queries, write the aggregate reports."""
    root = real_root()
    queries = owner_word_queries(root)
    if not queries:
        pytest.skip(NO_WORD_QUERIES)
    db = tmp_path_factory.mktemp("golden-word") / "index.db"
    harness = build_harness(root, db, queries)
    completeness = file_completeness(root, db, word_files(harness.files))
    run = run_search(harness.queries, harness.searcher)
    verdicts = tuple(evaluate(run, None, completeness, Targets()))
    owner = OwnerWordRun(run=run, completeness=completeness, verdicts=verdicts)
    write_reports(summarise(owner))
    return owner


@pytest.mark.real_data
def test_owner_word_queries_reach_full_recall_and_page_accuracy(owner_word: OwnerWordRun) -> None:
    run = owner_word.run

    assert not run.errors, f"queries with engine errors: {[e.query_id for e in run.errors]}"
    assert not failing_ids(run), f"queries failing: {list(failing_ids(run))}"
    assert run.overall.recall == 1.0, verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, verdict_summary(run)
    assert run.overall.must_not_violations == 0
    assert all(v.passed for v in owner_word.verdicts), [v.name for v in owner_word.verdicts]


@pytest.mark.real_data
def test_every_owner_word_file_is_indexed_or_recorded(owner_word: OwnerWordRun) -> None:
    completeness = owner_word.completeness

    assert completeness.total > 0, "no Word files under the owner's root"
    assert not completeness.silent_skips, f"silent skips: {len(completeness.silent_skips)}"
    unaccounted = completeness.total - completeness.indexed - completeness.failed
    assert unaccounted == 0, f"files neither indexed nor recorded as failed: {unaccounted}"


_SYNTHETIC_GOLDEN = """\
[[query]]
id = "pdf-only-001"
query = "synthetic phrase"
tags = []
author = "test"
expect = [ { file = "report.pdf", page = 1 } ]

[[query]]
id = "word-001"
query = "synthetic memo"
tags = []
author = "test"
expect = [ { file = "memo.docx", page = 2 } ]
"""


def _synthetic_root(tmp_path: Path) -> Path:
    """A fictional folder with a golden list that has one PDF and one Word query."""
    (tmp_path / REAL_GOLDEN).write_text(_SYNTHETIC_GOLDEN, encoding="utf-8")
    return tmp_path


def test_word_query_filter_keeps_only_word_queries(tmp_path: Path) -> None:
    queries = owner_word_queries(_synthetic_root(tmp_path))

    assert [q.id for q in queries] == ["word-001"]
    assert is_word_query(queries[0])


def test_word_query_filter_is_empty_without_word_queries(tmp_path: Path) -> None:
    pdf_only = _SYNTHETIC_GOLDEN.split("\n[[query]]", 1)[0] + "\n"
    (tmp_path / REAL_GOLDEN).write_text(pdf_only, encoding="utf-8")

    assert owner_word_queries(tmp_path) == []


def test_query_without_expected_locations_is_not_a_word_query() -> None:
    query = GoldenQuery(
        id="neg-001",
        query="absent",
        expect=(),
        must_not=(),
        options=QueryOptions(),
        tags=frozenset({"negative"}),
        author="test",
    )

    assert not is_word_query(query)


def test_unset_variable_skips_without_a_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(REAL_ENV, raising=False)

    with pytest.raises(pytest.skip.Exception, match="DOCSEARCH_REAL_DATA is not set"):
        real_root()


def test_missing_golden_file_skips_without_a_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(REAL_ENV, str(tmp_path))

    with pytest.raises(pytest.skip.Exception, match=r"golden\.toml is not in"):
        real_root()
