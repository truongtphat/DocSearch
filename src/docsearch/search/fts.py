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


def table_for(mode: SearchMode) -> str:
    """The FTS table for a mode. Fuzzy search needs the trigram table of M3."""
    if mode is SearchMode.NORMAL:
        return NORMAL_TABLE
    if mode is SearchMode.EXACT:
        return EXACT_TABLE
    raise QueryError("fuzzy search is not available yet")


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


def build_plan(query: Query) -> MatchPlan:
    """Table, MATCH text and filters for a parsed query."""
    return MatchPlan(
        table=table_for(query.mode),
        match=build_match(query),
        filters=query.filters,
        mode=query.mode,
    )
