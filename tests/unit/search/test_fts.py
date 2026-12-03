"""Tests for the FTS5 MATCH builder: quoting, OR groups, table choice, plan (M2-T09)."""

from __future__ import annotations

import pytest

from docsearch.search.fts import (
    EXACT_TABLE,
    NORMAL_TABLE,
    build_match,
    build_plan,
    quote_text,
    table_for,
    term_expression,
)
from docsearch.search.query import FilterSpec, Query, QueryError, SearchMode, Term


def _query(*terms: Term, mode: SearchMode = SearchMode.NORMAL) -> Query:
    return Query(terms=tuple(terms), filters=FilterSpec(), mode=mode)


def test_normal_mode_uses_the_accent_insensitive_table() -> None:
    assert table_for(SearchMode.NORMAL) == "pages_fts" == NORMAL_TABLE


def test_exact_mode_uses_the_exact_table() -> None:
    assert table_for(SearchMode.EXACT) == "pages_exact" == EXACT_TABLE


def test_fuzzy_mode_is_not_available_until_m3() -> None:
    with pytest.raises(QueryError, match="fuzzy"):
        table_for(SearchMode.FUZZY)


def test_quote_text_wraps_and_doubles_inner_quotes() -> None:
    assert quote_text("hop dong") == '"hop dong"'
    assert quote_text('a"b') == '"a""b"'
    assert quote_text('"') == '""""'


def test_single_term_is_one_quoted_string() -> None:
    assert term_expression(Term(text="hop")) == '"hop"'


def test_term_with_tokens_is_an_or_group() -> None:
    expression = term_expression(Term(text="2024", tokens=("amt2024",)))
    assert expression == '("2024" OR "amt2024")'


def test_several_tokens_are_all_alternatives() -> None:
    expression = term_expression(Term(text="1", tokens=("amt1", "d20240101")))
    assert expression == '("1" OR "amt1" OR "d20240101")'


def test_terms_are_joined_with_explicit_and() -> None:
    match = build_match(
        _query(
            Term(text="hop"),
            Term(text="dong", phrase=True),
            Term(text="2024", tokens=("amt2024",)),
        )
    )
    assert match == '"hop" AND "dong" AND ("2024" OR "amt2024")'


def test_nul_character_is_replaced_so_the_string_is_not_cut() -> None:
    assert quote_text("hop\x00dong") == '"hop dong"'


def test_grouped_term_after_a_plain_term_is_joined_with_and() -> None:
    match = build_match(_query(Term(text="mst"), Term(text="0123", tokens=("amt123",))))
    assert match == '"mst" AND ("0123" OR "amt123")'


def test_empty_query_is_rejected() -> None:
    with pytest.raises(QueryError, match="nothing to search for"):
        build_match(_query())


def test_plan_carries_table_match_filters_and_mode() -> None:
    spec = FilterSpec(folder="D:\\Tai", kinds=("pdf",))
    query = Query(terms=(Term(text="hop"),), filters=spec, mode=SearchMode.EXACT)
    plan = build_plan(query)
    assert plan.table == "pages_exact"
    assert plan.match == '"hop"'
    assert plan.filters == spec
    assert plan.mode is SearchMode.EXACT


def test_plan_for_normal_mode_uses_pages_fts() -> None:
    plan = build_plan(_query(Term(text="hop")))
    assert plan.table == "pages_fts"
    assert plan.mode is SearchMode.NORMAL


def test_plan_for_an_empty_query_is_rejected() -> None:
    with pytest.raises(QueryError):
        build_plan(_query())
