"""Recall per match type: the grouping, the JSON key and the Markdown table (M11-T09).

The report and the metrics hold numbers only; a query's text must not appear in either.
"""

from __future__ import annotations

import json
from pathlib import Path

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import QueryScore, aggregate, aggregate_by_match
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import SearchRun
from docsearch.domain.search_spec import MatchType


def _query(qid: str, match: MatchType, text: str = "hop dong") -> GoldenQuery:
    return GoldenQuery(
        id=qid,
        query=text,
        expect=(Location(file="a.pdf", page=1),),
        must_not=(),
        options=QueryOptions(match=match),
        tags=frozenset(),
        author="generated",
    )


def _score(qid: str, recall: float) -> QueryScore:
    return QueryScore(
        query_id=qid,
        recall=recall,
        precision=1.0,
        page_accuracy=1.0,
        must_not_violations=0,
        missed=(),
    )


def _sample_run() -> SearchRun:
    queries = [
        _query("q-1", MatchType.PREFIX),
        _query("q-2", MatchType.ANY),
        _query("q-3", MatchType.ALL),
        _query("q-4", MatchType.PREFIX),
    ]
    scores = [_score("q-1", 1.0), _score("q-2", 0.5), _score("q-3", 1.0), _score("q-4", 0.0)]
    return SearchRun(
        scores=tuple(scores),
        overall=aggregate(scores),
        by_tag={},
        seconds=0.1,
        by_match=aggregate_by_match(queries, scores),
    )


def test_by_match_groups_by_match_type_in_enum_order() -> None:
    queries = [
        _query("q-1", MatchType.PREFIX),
        _query("q-2", MatchType.ANY),
        _query("q-3", MatchType.ALL),
    ]
    scores = [_score("q-1", 1.0), _score("q-2", 0.5), _score("q-3", 1.0)]

    groups = aggregate_by_match(queries, scores)

    assert list(groups) == ["all", "any", "prefix"]
    assert groups["any"].recall == 0.5
    assert groups["any"].failed_ids == ("q-2",)
    assert groups["prefix"].count == 1


def test_by_match_has_no_entry_for_an_unused_match_type() -> None:
    queries = [_query("q-1", MatchType.CONTAINS)]

    assert list(aggregate_by_match(queries, [_score("q-1", 1.0)])) == ["contains"]


def test_json_report_carries_by_match(tmp_path: Path) -> None:
    path = tmp_path / "accuracy.json"

    write_json(
        path,
        title="t",
        search=_sample_run(),
        text=None,
        completeness=None,
        verdicts=[],
    )

    payload = json.loads(path.read_text(encoding="utf-8"))
    by_match = payload["search"]["by_match"]
    assert list(by_match) == ["all", "any", "prefix"]
    assert by_match["prefix"]["count"] == 2
    assert by_match["prefix"]["recall"] == 0.5


def test_markdown_report_has_a_by_match_type_table(tmp_path: Path) -> None:
    path = tmp_path / "accuracy.md"

    write_markdown(
        path,
        title="t",
        search=_sample_run(),
        text=None,
        completeness=None,
        verdicts=[],
    )

    text = path.read_text(encoding="utf-8")
    section = text.split("### By match type", 1)[1].split("### ", 1)[0]
    assert "| Scope | Queries |" in section
    assert "| any | 1 | 0.5000 |" in section
    assert "| prefix | 2 | 0.5000 |" in section
