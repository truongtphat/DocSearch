"""Safe FTS5 MATCH expressions and the table to query for a search mode (M2-T09, D-024).

Every term is wrapped in double quotes with inner quotes doubled, so FTS5 syntax characters
and keywords (AND, OR, NOT, NEAR, *, -, :, ^, parentheses) are read as plain text and can never
raise a syntax error. Terms are joined with an explicit AND. A word with finance tokens becomes
`("word" OR "amt2024")`. Column names are never written into the expression, so
a bare term searches every column of the table (`text_search` and `extra_tokens`).

This module builds strings only. It runs no SQL: M2-T10 executes :class:`MatchPlan` through an
injected connection. Pure functions, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.domain.models import FuzzyTerm
from docsearch.search.fuzzy import candidate_grams, is_fuzzy_word
from docsearch.search.query import FilterSpec, Query, QueryError, SearchMode, Term

NORMAL_TABLE = "pages_fts"
EXACT_TABLE = "pages_exact"


@dataclass(frozen=True)
class MatchPlan:
    """Everything M2-T10 needs to run a search: table, MATCH text and filters.

    Use ``table`` and ``match`` as `SELECT ... FROM <table> WHERE <table> MATCH ?` with
    ``match`` as the bound parameter.
    """

    table: str
    match: str
    filters: FilterSpec
    mode: SearchMode
    fuzzy: tuple[FuzzyTerm, ...] = ()


def table_for(mode: SearchMode) -> str:
    """The FTS table for a mode. Fuzzy search ranks its exact hits on the normal table (M3-T10)."""
    if mode is SearchMode.EXACT:
        return EXACT_TABLE
    return NORMAL_TABLE


def quote_text(text: str) -> str:
    """Wrap text in FTS5 double quotes; an inner double quote is doubled.

    A NUL character would end the FTS5 query string early (SQLite reports it as an unterminated
    string), so it is replaced by a space first.
    """
    cleaned = text.replace("\x00", " ")
    return '"' + cleaned.replace('"', '""') + '"'


def term_expression(term: Term) -> str:
    """One term as an FTS5 expression: a quoted string, or an OR group with its tokens."""
    alternatives = (term.text, *term.tokens)
    if len(alternatives) == 1:
        return quote_text(term.text)
    return "(" + " OR ".join(quote_text(alt) for alt in alternatives) + ")"


def build_match(query: Query) -> str:
    """The MATCH text for a query. Raises QueryError when there is nothing to search for.

    Terms are joined with an explicit AND: FTS5 rejects a parenthesised group that follows a
    quoted string without an operator (`"a" ("b" OR "c")` is a syntax error).
    """
    if query.is_empty:
        raise QueryError("nothing to search for")
    return " AND ".join(term_expression(term) for term in query.terms)


def fuzzy_term(term: Term) -> FuzzyTerm:
    """A term as its exact MATCH text, plus its word and candidate trigrams when it can be fuzzy."""
    exact = term_expression(term)
    if term.phrase or not is_fuzzy_word(term.text):
        return FuzzyTerm(exact=exact)
    grams = candidate_grams(term.text)
    return FuzzyTerm(
        exact=exact,
        word=term.text,
        candidates=tuple(quote_text(gram) for gram in grams),
    )


def build_plan(query: Query) -> MatchPlan:
    """Table, MATCH text and filters for a parsed query.

    Fuzzy plans carry one :class:`FuzzyTerm` per term; the match text is the normal one, so the
    exact hits rank as they do in normal search.
    """
    fuzzy: tuple[FuzzyTerm, ...] = ()
    if query.mode is SearchMode.FUZZY:
        fuzzy = tuple(fuzzy_term(term) for term in query.terms)
    return MatchPlan(
        table=table_for(query.mode),
        match=build_match(query),
        filters=query.filters,
        mode=query.mode,
        fuzzy=fuzzy,
    )
