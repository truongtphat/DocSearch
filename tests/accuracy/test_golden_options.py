"""Golden list for the M11 search options on set A: match types, date filters, browses (M11-T09).

Set A is generated, its modified times are spread over about two years, and the options list
from ``build_option_golden`` runs through ``SearchService`` by the accuracy harness. Every
group must exist, reach full recall and page accuracy, and never return a must-not location.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, dump_golden, load_golden
from docsearch.accuracy.runner import SearchRun, Targets, evaluate, run_search
from docsearch.domain.search_spec import MatchType
from docsearch_testkit.golden_options import build_option_golden, spread_mtimes
from docsearch_testkit.pdf_gen import generate_set_a
from tests.accuracy.golden_support import Harness, build_harness, verdict_summary

SET_DOCUMENTS = 30
GROUPS = ("any", "phrase", "prefix", "contains", "date", "browse")
MATCH_TYPES = tuple(match.value for match in MatchType)


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Harness:
    """Set A with spread modified times, indexed, with its options golden list."""
    base = tmp_path_factory.mktemp("golden-options")
    root = base / "set_a"
    generate_set_a(root, count=SET_DOCUMENTS)
    days = spread_mtimes(root, start=dt.date(2023, 1, 2), step_days=23)
    queries = build_option_golden(root, days)
    return build_harness(root, base / "index.db", queries)


@pytest.fixture(scope="module")
def run(generated: Harness) -> SearchRun:
    return run_search(generated.queries, generated.searcher)


def _group(query: GoldenQuery) -> str:
    return query.id.split("-")[1]


def test_every_group_has_at_least_three_queries(generated: Harness) -> None:
    counts = Counter(_group(query) for query in generated.queries)

    assert set(GROUPS) <= set(counts)
    for group in GROUPS:
        assert counts[group] >= 3, group


def test_options_list_reaches_full_recall_and_page_accuracy(run: SearchRun) -> None:
    assert not run.errors, [error.query_id for error in run.errors]
    assert run.overall.recall == 1.0, verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, verdict_summary(run)


def test_browse_queries_have_files_outside_their_filter(generated: Harness) -> None:
    browses = [q for q in generated.queries if _group(q) == "browse"]

    assert browses
    assert all(query.must_not for query in browses)


def test_no_must_not_location_is_returned(run: SearchRun) -> None:
    violating = [score.query_id for score in run.scores if score.must_not_violations]

    assert violating == []


def test_options_list_passes_the_search_verdicts(run: SearchRun) -> None:
    verdicts = evaluate(run, None, None, Targets())

    assert all(verdict.passed for verdict in verdicts), [v.name for v in verdicts]


def test_by_match_covers_every_match_type_and_every_query(
    generated: Harness, run: SearchRun
) -> None:
    plain_groups = [q for q in generated.queries if _group(q) in ("date", "browse")]
    assert set(run.by_match) == set(MATCH_TYPES)
    assert list(run.by_match) == list(MATCH_TYPES)
    assert sum(agg.count for agg in run.by_match.values()) == len(generated.queries)
    assert run.by_match[MatchType.ALL.value].count == len(plain_groups)


def test_options_list_round_trips_through_the_writer(tmp_path: Path, generated: Harness) -> None:
    path = tmp_path / "options.toml"

    dump_golden(generated.queries, path)

    assert load_golden(path) == list(generated.queries)
