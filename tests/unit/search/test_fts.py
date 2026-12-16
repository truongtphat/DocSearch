"""Tests for the FTS5 MATCH builder: quoting, OR groups, table choice, plan (M2-T09)."""

from __future__ import annotations

import pytest

from docsearch.search.fts import (
    EXACT_TABLE,
    NORMAL_TABLE,
    TRIGRAM_TABLE,
    build_match,
    build_plan,
    quote_text,
    table_for,
    term_expression,
)
from docsearch.search.query import (
    FilterSpec,
    MatchType,
    Query,
    QueryError,
    SearchMode,
    Term,
)


def _query(*terms: Term, mode: SearchMode = SearchMode.NORMAL) -> Query:
    return Query(terms=tuple(terms), filters=FilterSpec(), mode=mode)


def test_normal_mode_uses_the_accent_insensitive_table() -> None:
    assert table_for(SearchMode.NORMAL) == "pages_fts" == NORMAL_TABLE


def test_exact_mode_uses_the_exact_table() -> None:
    assert table_for(SearchMode.EXACT) == "pages_exact" == EXACT_TABLE


def test_fuzzy_mode_ranks_exact_hits_on_the_normal_table() -> None:
    assert table_for(SearchMode.FUZZY) == "pages_fts"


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


# --- Match types (M11-T01, D-080) ---


def _typed(*terms: Term, match: MatchType) -> Query:
    return Query(terms=tuple(terms), filters=FilterSpec(), mode=SearchMode.NORMAL, match=match)


def test_any_joins_terms_with_or() -> None:
    query = _typed(Term(text="hop"), Term(text="dong"), match=MatchType.ANY)
    assert build_match(query) == '"hop" OR "dong"'


def test_any_keeps_finance_alternatives_in_their_group() -> None:
    query = _typed(Term(text="a"), Term(text="b", tokens=("amt1",)), match=MatchType.ANY)
    assert build_match(query) == '"a" OR ("b" OR "amt1")'


def test_all_still_joins_with_and() -> None:
    query = _typed(Term(text="a"), Term(text="b", tokens=("amt1",)), match=MatchType.ALL)
    assert build_match(query) == '"a" AND ("b" OR "amt1")'


def test_prefix_term_is_quoted_with_star_outside_the_quotes() -> None:
    assert term_expression(Term(text="thanh", prefix=True)) == '"thanh"*'


def test_phrase_term_is_one_quoted_string() -> None:
    query = _typed(Term(text="hop dong thue nha", phrase=True), match=MatchType.PHRASE)
    assert build_match(query) == '"hop dong thue nha"'


def test_contains_uses_the_trigram_table() -> None:
    assert table_for(SearchMode.NORMAL, MatchType.CONTAINS) == TRIGRAM_TABLE == "pages_tri"
    query = _typed(Term(text="0015"), match=MatchType.CONTAINS)
    plan = build_plan(query)
    assert plan.table == "pages_tri"
    assert plan.match_type is MatchType.CONTAINS


@pytest.mark.parametrize(
    "match", [MatchType.ALL, MatchType.ANY, MatchType.PHRASE, MatchType.PREFIX]
)
def test_other_match_types_keep_the_fts_tables(match: MatchType) -> None:
    assert table_for(SearchMode.NORMAL, match) == NORMAL_TABLE
    assert table_for(SearchMode.EXACT, match) == EXACT_TABLE


def test_default_plan_has_phrase_match() -> None:
    plan = build_plan(_query(Term(text="hop")))
    assert plan.match_type is MatchType.PHRASE  # the default (D-093)
