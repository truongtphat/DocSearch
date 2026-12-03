"""Tests for the golden query format: loader validation, example file and TOML round trip."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.accuracy.golden import (
    GoldenFormatError,
    GoldenQuery,
    Location,
    QueryOptions,
    dump_golden,
    load_golden,
)
from docsearch.domain.enums import FileKind

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden"

VALID_QUERY = """[[query]]
id = "ok-001"
query = "hop dong"
author = "generated"
expect = [ { file = "a/b.pdf", page = 1 } ]
"""


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "golden.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_example_file_loads() -> None:
    queries = load_golden(FIXTURES / "example.toml")

    assert len(queries) == 5
    first = queries[0]
    assert first.id == "vi-noaccent-001"
    assert first.query == "hop dong thue nha"
    assert first.tags == frozenset({"no_accents", "phrase"})
    assert first.options == QueryOptions(exact=False, fuzzy=False, kind=FileKind.PDF, folder="2024")
    assert first.expect == (Location(file="2024/Hop dong/HD_thue_nha_015.pdf", page=2),)
    assert first.must_not == (Location(file="2023/Bao cao/BC_01.pdf", page=None),)
    money = queries[1]
    assert money.expect[1] == Location(file="2024/Hop dong/HD_thue_nha_015.pdf", page=3)
    code = queries[3]
    assert code.options.exact is True
    assert code.expect == (Location(file="2024/Hop dong/HD_thue_nha_015.pdf", page=None),)
    negative = queries[4]
    assert negative.expect == ()
    assert "negative" in negative.tags


@pytest.mark.parametrize(
    ("snippet", "expected"),
    [
        (
            VALID_QUERY + VALID_QUERY,
            "query #2 (id=ok-001): id: duplicate of query #1",
        ),
        (
            VALID_QUERY.replace(
                'author = "generated"', 'author = "generated"\ntags = ["nonsense"]'
            ),
            "query #1 (id=ok-001): tags: unknown tag 'nonsense'",
        ),
        (
            VALID_QUERY.replace("page = 1", "page = 0"),
            "query #1 (id=ok-001): expect.page: must be an integer of 1 or more",
        ),
        (
            VALID_QUERY.replace("page = 1", "page = 1.5"),
            "query #1 (id=ok-001): expect.page: must be an integer of 1 or more",
        ),
        (
            VALID_QUERY.replace(
                'author = "generated"', 'author = "generated"\noptions = { colour = "red" }'
            ),
            "query #1 (id=ok-001): options: unknown option 'colour'",
        ),
        (
            VALID_QUERY.replace('{ file = "a/b.pdf", page = 1 }', "{ page = 1 }"),
            "query #1 (id=ok-001): expect.file: missing or not a string",
        ),
        (
            VALID_QUERY.replace('id = "ok-001"', 'id = "Bad_ID"'),
            "query #1 (id=Bad_ID): id: must match [a-z0-9-]+",
        ),
        (
            VALID_QUERY.replace('id = "ok-001"\n', ""),
            "query #1 (id=<missing>): id: missing",
        ),
        (
            VALID_QUERY.replace('query = "hop dong"', 'query = "  "'),
            "query #1 (id=ok-001): query: missing or empty",
        ),
        (
            VALID_QUERY.replace('author = "generated"\n', ""),
            "query #1 (id=ok-001): author: missing or empty",
        ),
        (
            VALID_QUERY.replace(
                'author = "generated"', 'author = "generated"\noptions = { type = "exe" }'
            ),
            "query #1 (id=ok-001): options.type: not a known file type",
        ),
        (
            VALID_QUERY.replace('{ file = "a/b.pdf", page = 1 }', '{ file = "a\\\\b.pdf" }'),
            "query #1 (id=ok-001): expect.file: use / separators",
        ),
        (
            VALID_QUERY.replace('expect = [ { file = "a/b.pdf", page = 1 } ]', "expect = []"),
            "query #1 (id=ok-001): expect: empty; only a query with tag 'negative'",
        ),
    ],
)
def test_validation_errors(tmp_path: Path, snippet: str, expected: str) -> None:
    path = _write(tmp_path, snippet)

    with pytest.raises(GoldenFormatError) as info:
        load_golden(path)

    assert expected in str(info.value)


def test_dump_load_roundtrip(tmp_path: Path) -> None:
    original = [
        GoldenQuery(
            id="rt-001",
            query='Hợp "đồng" \\ thuê nhà',
            expect=(Location(file="2024/a b/c.pdf", page=3), Location(file="x/y.docx")),
            must_not=(Location(file="2023/d.pdf", page=None),),
            options=QueryOptions(exact=True, fuzzy=False, kind=FileKind.DOCX, folder="2024"),
            tags=frozenset({"accents", "phrase"}),
            author="P1",
        ),
        GoldenQuery(
            id="rt-002",
            query="zqxv",
            expect=(),
            must_not=(),
            options=QueryOptions(),
            tags=frozenset({"negative"}),
            author="generated",
        ),
    ]
    path = tmp_path / "round.toml"

    dump_golden(original, path)
    loaded = load_golden(path)

    assert loaded == original
