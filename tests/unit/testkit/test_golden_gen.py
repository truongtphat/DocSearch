"""Tests for the golden list generator: categories, oracle independence and money/date formats."""

from __future__ import annotations

import ast
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.accuracy.golden import GoldenQuery, Location, dump_golden, load_golden
from docsearch_testkit import golden_gen
from docsearch_testkit.golden_gen import amount_variants, build_golden, find_locations, fold
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import iter_truth

REQUIRED_TAGS = frozenset(
    {
        "accents",
        "no_accents",
        "d_letter",
        "case",
        "phrase",
        "word",
        "number",
        "date",
        "money",
        "code",
        "person_name",
        "company_name",
        "english",
        "line_break",
        "table",
        "header_footer",
        "negative",
    }
)


@pytest.fixture(scope="module")
def set_a(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Fifteen set A documents shared by this module's tests."""
    folder = tmp_path_factory.mktemp("set_a")
    generate_set_a(folder, count=15, seed=1234)
    return folder


@pytest.fixture(scope="module")
def queries(set_a: Path) -> list[GoldenQuery]:
    """The golden list built from the shared set A."""
    return build_golden(set_a)


def _page_texts(root: Path) -> Iterator[tuple[str, int, str]]:
    for _, truth in iter_truth(root):
        for unit in truth.units:
            yield truth.file, unit.number, unit.text


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return kept.replace("đ", "d").replace("Đ", "D")


def test_build_golden_categories(queries: list[GoldenQuery]) -> None:
    tags: set[str] = set()
    for query in queries:
        tags |= query.tags

    assert tags >= REQUIRED_TAGS
    assert len(queries) >= 60
    ids = [query.id for query in queries]
    assert len(ids) == len(set(ids))


def test_non_negative_queries_have_expectations(queries: list[GoldenQuery]) -> None:
    positive = [query for query in queries if "negative" not in query.tags]
    negative = [query for query in queries if "negative" in query.tags]

    assert positive
    assert all(query.expect for query in positive)
    assert len(negative) == golden_gen.NEGATIVE_COUNT
    assert all(query.expect == () for query in negative)


def test_oracle_finds_known_phrase(set_a: Path) -> None:
    accented = [
        (file, number, line)
        for file, number, text in _page_texts(set_a)
        for line in text.split("\n")[1:-1]
        if _strip_accents(line) != line
    ]
    file, number, line = accented[0]
    phrase = " ".join(line.split()[:3]).strip(" .,:;()")
    stripped = _strip_accents(phrase)

    locations = find_locations(set_a, stripped)

    assert stripped != phrase
    assert Location(file=file, page=number) in locations


def test_money_query_matches_all_formats(set_a: Path, queries: list[GoldenQuery]) -> None:
    texts = {(file, number): text for file, number, text in _page_texts(set_a)}
    money = [query for query in queries if "money" in query.tags]
    assert money

    for query in money:
        value = int(re.sub(r"\D", "", query.query))
        other_formats = [v for v in amount_variants(value) if v != query.query]
        written_elsewhere = [
            loc
            for loc in query.expect
            if loc.page is not None and any(v in texts[(loc.file, loc.page)] for v in other_formats)
        ]
        assert written_elsewhere, query.id


def test_generated_list_round_trips(
    set_a: Path, queries: list[GoldenQuery], tmp_path: Path
) -> None:
    path = tmp_path / "golden.toml"

    dump_golden(queries, path)

    assert load_golden(path) == queries


def test_oracle_folding_matches_spec() -> None:
    assert fold("Hợp Đồng  thuê\nnhà") == "hop dong thue nha"
    assert fold("Đđ") == "dd"


def test_oracle_does_not_import_text() -> None:
    source = Path(golden_gen.__file__).read_text(encoding="utf-8")
    imported: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)

    assert not [name for name in imported if name.startswith("docsearch.text")]


DATE_TEXT = re.compile(
    r"\d{2}[/.-]\d{2}[/.-]\d{4}|\d{4}-\d{2}-\d{2}|ngày \d{2} tháng \d{2} năm \d{4}"
)


def test_date_queries_cross_formats(set_a: Path, queries: list[GoldenQuery]) -> None:
    texts = {(file, number): text for file, number, text in _page_texts(set_a)}
    dates = [query for query in queries if "date" in query.tags]
    assert dates

    for query in dates:
        written = {
            match
            for loc in query.expect
            if loc.page is not None
            for match in DATE_TEXT.findall(texts[(loc.file, loc.page)])
        }
        assert any(text != query.query for text in written), query.id


def test_english_queries_are_english_words(queries: list[GoldenQuery]) -> None:
    english = [query for query in queries if "english" in query.tags]

    assert english
    assert all(query.query.isascii() and not re.search(r"[\d:]", query.query) for query in english)


def test_whole_word_oracle_does_not_match_a_longer_name() -> None:
    pages = [
        golden_gen._Page(file="a.pdf", number=1, text="Đại diện: Đặng Thị Ánh - Giám đốc"),
        golden_gen._Page(file="b.pdf", number=1, text="Đại diện: Đặng Thị An - Giám đốc"),
    ]
    needle = ("Đặng Thị An",)

    whole = golden_gen._search(pages, needle, "plain", bounded=False, whole_word=True)
    substring = golden_gen._search(pages, needle, "plain", bounded=False)

    assert whole == [Location(file="b.pdf", page=1)]
    assert [loc.file for loc in substring] == ["a.pdf", "b.pdf"]
