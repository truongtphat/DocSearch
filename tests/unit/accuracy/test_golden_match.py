"""The ``match`` option of a golden query: parsing, writing and the error message (M11-T09)."""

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
from docsearch.domain.search_spec import MatchType

HEADER = 'id = "t-001"\nquery = "hop dong"\ntags = []\nauthor = "generated"\n'
EXPECT = 'expect = [ { file = "a.pdf", page = 1 } ]\n'


def _write(path: Path, options: str) -> Path:
    path.write_text(f"[[query]]\n{HEADER}options = {options}\n{EXPECT}", encoding="utf-8")
    return path


def _query(match: MatchType) -> GoldenQuery:
    return GoldenQuery(
        id="t-001",
        query="hop dong",
        expect=(Location(file="a.pdf", page=1),),
        must_not=(),
        options=QueryOptions(match=match),
        tags=frozenset(),
        author="generated",
    )


def test_match_option_is_read_as_a_match_type(tmp_path: Path) -> None:
    path = _write(tmp_path / "golden.toml", '{ match = "prefix" }')

    (query,) = load_golden(path)

    assert query.options.match is MatchType.PREFIX


def test_missing_match_option_means_all_words(tmp_path: Path) -> None:
    path = _write(tmp_path / "golden.toml", "{ exact = false }")

    (query,) = load_golden(path)

    assert query.options.match is MatchType.ALL


def test_unknown_match_value_names_the_field(tmp_path: Path) -> None:
    path = _write(tmp_path / "golden.toml", '{ match = "similar" }')

    with pytest.raises(GoldenFormatError) as caught:
        load_golden(path)

    assert "options.match" in caught.value.message
    assert "t-001" in caught.value.message


def test_non_text_match_value_is_an_error(tmp_path: Path) -> None:
    path = _write(tmp_path / "golden.toml", "{ match = 3 }")

    with pytest.raises(GoldenFormatError, match=r"options\.match"):
        load_golden(path)


def test_writer_omits_match_when_it_is_all(tmp_path: Path) -> None:
    path = tmp_path / "all.toml"

    dump_golden([_query(MatchType.ALL)], path)

    assert "match" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("match", [MatchType.ANY, MatchType.PHRASE, MatchType.CONTAINS])
def test_writer_round_trips_a_match_type(tmp_path: Path, match: MatchType) -> None:
    path = tmp_path / "match.toml"
    query = _query(match)

    dump_golden([query], path)

    assert f'match = "{match.value}"' in path.read_text(encoding="utf-8")
    assert load_golden(path) == [query]
