"""Hostile search text against a real FTS5 table built from 0001_initial.sql (M2-T09).

Every input goes through the real parser, the MATCH builder and SQLite. No input may raise
sqlite3.OperationalError (FTS5 syntax error). Pages are synthetic and indexed the way the
indexing service does it: normalised search text plus finance tokens.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.migrate import open_migrated_index
from docsearch.search.fts import build_plan, term_expression
from docsearch.search.query import MatchType, QueryError, QueryParser, SearchMode, Term
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages import builtin_registry
from docsearch.text.normalize import Normalizer

_PAGE_TEXT = (
    "Hợp đồng thuê nhà số HD-2024/01, tổng 1.500.000 đ, ngày 15/03/2024. MST 0123456789-001"
)

_HOSTILE = (
    '"',
    '""',
    '" OR "',
    '"hop dong',
    'hop dong"',
    "*",
    "hop*",
    "*hop",
    "NEAR",
    "NEAR(hop dong, 3)",
    "hop NEAR dong",
    "-",
    "-hop",
    "hop -dong",
    "NOT hop",
    "hop NOT dong",
    "AND",
    "OR",
    "hop OR",
    "OR hop",
    "hop AND OR NOT",
    ":",
    "text_search:hop",
    "extra_tokens:amt2024",
    "pages_fts:x",
    "^",
    "^hop",
    "hop^2",
    "(",
    ")",
    "((hop)",
    "(hop))",
    "()",
    "{text_search}: hop",
    "[hop]",
    "+hop",
    "hop;",
    "'hop'",
    "\x00",
    "hop\x00dong",
    "\\",
    "D:\\Tai lieu\\",
    "/",
    "%",
    "_",
    "?",
    "@#$%^&*()",
    ";DROP TABLE pages;--",
    "1.500.000 đ",
    "15/03/2024",
    "2024",
    "MST: 0123456789-001",
    " ".join(["hop"] * 200),
    "hợp đồng " * 100,
)

_BAD_FILTER_INPUTS = ("type:", "folder:", "year:", "date:..", "date:0000-03", "date:0000-Q1")


@pytest.fixture(scope="module")
def parser() -> QueryParser:
    packs = builtin_registry().enabled(("vi", "en"))
    return QueryParser(Normalizer(packs), FinanceTokenizer(packs))


@pytest.fixture
def db(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = open_migrated_index(tmp_path / "index.db")
    _add_page(conn, _PAGE_TEXT)
    try:
        yield conn
    finally:
        conn.close()


def _add_page(conn: sqlite3.Connection, original: str) -> None:
    packs = builtin_registry().enabled(("vi", "en"))
    normalizer = Normalizer(packs)
    finance = FinanceTokenizer(packs)
    conn.execute("INSERT INTO roots (path) VALUES (?)", ("D:\\Synthetic",))
    root_id = conn.execute("SELECT id FROM roots").fetchone()[0]
    cursor = conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) VALUES (?, ?, ?, ?, ?, ?)",
        (root_id, "D:\\Synthetic\\hop_dong.pdf", 10, 0, "pdf", "complete"),
    )
    conn.execute(
        "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, source)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (
            cursor.lastrowid,
            1,
            normalizer.normalize_for_search(original, keep_accents=True),
            normalizer.normalize_for_search(original),
            finance.extra_tokens(original),
            "text",
        ),
    )


def _run_match(conn: sqlite3.Connection, table: str, match: str) -> int:
    """Number of matching rows. Fails the test, naming the MATCH text, when SQLite rejects it."""
    try:
        rows = conn.execute(f"SELECT rowid FROM {table} WHERE {table} MATCH ?", (match,)).fetchall()
    except sqlite3.OperationalError as exc:
        pytest.fail(f"FTS5 rejected MATCH {match!r}: {exc}")
    return len(rows)


@pytest.mark.parametrize("text", _HOSTILE)
def test_hostile_text_never_raises_an_fts_error(
    db: sqlite3.Connection, parser: QueryParser, text: str
) -> None:
    for mode in (SearchMode.NORMAL, SearchMode.EXACT):
        query = parser.parse(text, mode=mode)
        if query.is_empty:
            with pytest.raises(QueryError):
                build_plan(query)
            continue
        plan = build_plan(query)
        count = _run_match(db, plan.table, plan.match)
        assert count in (0, 1)  # one synthetic page exists


@pytest.mark.parametrize("text", _BAD_FILTER_INPUTS)
def test_bad_filter_words_fail_in_the_parser_not_in_sqlite(parser: QueryParser, text: str) -> None:
    with pytest.raises(QueryError):
        parser.parse(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("hợp đồng", 1),
        ("hop dong", 1),
        ('"hợp đồng thuê nhà"', 1),
        ('"thuê hợp đồng"', 0),
        ("hop nonexistent", 0),
        ("1500000", 1),  # plain number matches the amount token of "1.500.000"
        ("1.500.000", 1),
        ("15/03/2024", 1),
        ("2024", 1),
        ("0123456789001", 1),  # compact code token from the "MST" label
        ("MST 0123456789", 1),
    ],
)
def test_real_queries_find_the_synthetic_page(
    db: sqlite3.Connection, parser: QueryParser, text: str, expected: int
) -> None:
    plan = build_plan(parser.parse(text))
    assert _run_match(db, plan.table, plan.match) == expected


def test_accent_sensitive_exact_mode_only_matches_the_right_accents(
    db: sqlite3.Connection, parser: QueryParser
) -> None:
    right = build_plan(parser.parse("hợp", mode=SearchMode.EXACT))
    wrong = build_plan(parser.parse("hop", mode=SearchMode.EXACT))
    assert _run_match(db, right.table, right.match) == 1
    assert _run_match(db, wrong.table, wrong.match) == 0


_MATCH_TYPES_TO_TRY = (MatchType.ANY, MatchType.PHRASE, MatchType.PREFIX, MatchType.CONTAINS)


@pytest.mark.parametrize("match", _MATCH_TYPES_TO_TRY)
@pytest.mark.parametrize("text", _HOSTILE)
def test_hostile_text_never_raises_an_fts_error_for_match_types(
    db: sqlite3.Connection, parser: QueryParser, text: str, match: MatchType
) -> None:
    try:
        query = parser.parse(text, match=match)
    except QueryError:
        return  # refused before SQLite, as too short or not combinable
    if query.is_empty:
        return
    plan = build_plan(query)
    assert _run_match(db, plan.table, plan.match) in (0, 1)  # one synthetic page exists


def test_prefix_star_stays_outside_the_quotes_for_hostile_word() -> None:
    assert term_expression(Term(text='a"b*', prefix=True)) == '"a""b*"*'


def test_prefix_word_matches_the_start_of_a_page_word(
    db: sqlite3.Connection, parser: QueryParser
) -> None:
    found = build_plan(parser.parse("hop", match=MatchType.PREFIX))
    missing = build_plan(parser.parse("ong", match=MatchType.PREFIX))
    assert _run_match(db, found.table, found.match) == 1  # "hop" starts "hop" of the page
    assert _run_match(db, missing.table, missing.match) == 0  # "ong" does not start a word
