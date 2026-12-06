"""Behaviour tests for the query parser: words, phrases, filters, finance tokens (M2-T09).

All sample text is synthetic. Ambiguous numbers are read with the Vietnamese pack first.
"""

from __future__ import annotations

import unicodedata
from datetime import date

import pytest

from docsearch.search.query import FilterSpec, QueryError, QueryParser, SearchMode
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages import builtin_registry
from docsearch.text.normalize import Normalizer

_HOSTILE = (
    '"',
    '""',
    '"unclosed phrase',
    "*",
    "a*",
    "NEAR",
    "NEAR(a b, 2)",
    "-",
    "-word",
    ":",
    "text:",
    "text_search: x",
    "^",
    "^term",
    "(",
    ")",
    "((a)",
    "AND",
    "OR",
    "NOT",
    "a OR b",
    "a NOT b",
    "a AND",
    "+a",
    "'quoted'",
    "a\x00b",
    "\x00",
    ";DROP TABLE pages;--",
)

# Filter words with no usable value: a known key with a bad value is a QueryError, not a crash.
_BAD_FILTER_WORDS = (
    "folder:",
    'folder:""',
    "type:",
    "year:",
    "date:..",
)


@pytest.fixture(scope="module")
def parser() -> QueryParser:
    packs = builtin_registry().enabled(("vi", "en"))
    return QueryParser(Normalizer(packs), FinanceTokenizer(packs))


def _texts(parser: QueryParser, text: str) -> list[str]:
    return [term.text for term in parser.parse(text).terms]


def test_plain_words_become_separate_terms(parser: QueryParser) -> None:
    query = parser.parse("Hợp đồng thuê nhà")
    assert [term.text for term in query.terms] == ["hop", "dong", "thue", "nha"]
    assert not any(term.phrase for term in query.terms)
    assert query.mode is SearchMode.NORMAL


def test_decomposed_vietnamese_gives_the_same_terms(parser: QueryParser) -> None:
    decomposed = unicodedata.normalize("NFD", "Hợp đồng thuê nhà")
    assert _texts(parser, decomposed) == _texts(parser, "Hợp đồng thuê nhà")


def test_quoted_phrase_is_one_phrase_term(parser: QueryParser) -> None:
    query = parser.parse('"hợp đồng" nhà')
    assert [(term.text, term.phrase) for term in query.terms] == [
        ("hop dong", True),
        ("nha", False),
    ]


def test_unclosed_quote_runs_to_the_end(parser: QueryParser) -> None:
    assert _texts(parser, '"hợp đồng thuê') == ["hop dong thue"]


def test_punctuation_only_words_are_dropped(parser: QueryParser) -> None:
    assert parser.parse('- * : ^ "" ()').is_empty


def test_empty_input_is_empty(parser: QueryParser) -> None:
    assert parser.parse("   ").is_empty


def test_extra_spaces_and_tabs_do_not_create_terms(parser: QueryParser) -> None:
    assert _texts(parser, "  a \t b\n c  ") == ["a", "b", "c"]


def test_a_plain_four_digit_number_expands_to_its_amount_token(parser: QueryParser) -> None:
    (term,) = parser.parse("2024").terms
    assert term.text == "2024"
    assert term.tokens == ("amt2024",)


def test_a_date_word_expands_to_its_date_token(parser: QueryParser) -> None:
    (term,) = parser.parse("15/03/2024").terms
    assert term.tokens == ("d20240315",)


def test_a_grouped_amount_expands_to_its_amount_token(parser: QueryParser) -> None:
    (term,) = parser.parse("1.500.000").terms
    assert term.tokens == ("amt1500000",)


def test_a_short_number_has_no_token(parser: QueryParser) -> None:
    (term,) = parser.parse("15").terms
    assert term.tokens == ()


@pytest.mark.parametrize(
    "word",
    [
        "HĐ.01.XY1234567890.05.010124",
        "HĐ.01.XY1234567890.05.010124/ABCD-0109876541",
        "ABC.2024",
        "PO-2024-17",
        "QĐ.12.2025",
    ],
)
def test_a_finance_fragment_inside_a_longer_word_is_not_an_alternative(
    parser: QueryParser, word: str
) -> None:
    (term,) = parser.parse(word).terms
    assert term.tokens == ()


def test_a_labelled_code_word_still_expands(parser: QueryParser) -> None:
    (term,) = parser.parse("MST:0109876541").terms
    assert term.tokens == ("0109876541",)


def test_phrases_are_never_expanded(parser: QueryParser) -> None:
    (term,) = parser.parse('"2024"').terms
    assert term.phrase
    assert term.tokens == ()


def test_exact_mode_keeps_accents_and_has_no_tokens(parser: QueryParser) -> None:
    query = parser.parse("Hợp 2024", mode=SearchMode.EXACT)
    assert [term.text for term in query.terms] == ["hợp", "2024"]
    assert all(term.tokens == () for term in query.terms)
    assert query.mode is SearchMode.EXACT


def test_type_filter_is_lower_cased_and_accumulates(parser: QueryParser) -> None:
    query = parser.parse("hợp đồng type:.DOCX type:pdf type:docx")
    assert query.filters.kinds == ("docx", "pdf")
    assert _texts(parser, "hợp đồng type:pdf") == ["hop", "dong"]


def test_unknown_type_value_is_rejected(parser: QueryParser) -> None:
    with pytest.raises(QueryError, match="type filter"):
        parser.parse("hợp type:exe")


def test_folder_filter_with_quotes_keeps_spaces(parser: QueryParser) -> None:
    query = parser.parse('hợp folder:"D:\\Tai lieu\\2024"')
    assert query.filters.folder == "D:\\Tai lieu\\2024"
    assert [term.text for term in query.terms] == ["hop"]


def test_folder_filter_accepts_slashes_and_drops_trailing_separator(parser: QueryParser) -> None:
    assert parser.parse("folder:D:/Tai/").filters.folder == "D:\\Tai"


def test_folder_filter_without_value_is_rejected(parser: QueryParser) -> None:
    with pytest.raises(QueryError, match="folder filter"):
        parser.parse("folder: hop")


def test_year_filter_is_the_whole_calendar_year(parser: QueryParser) -> None:
    spec = parser.parse("year:2024").filters
    assert spec.modified_from == date(2024, 1, 1)
    assert spec.modified_to == date(2024, 12, 31)


def test_year_range_filter(parser: QueryParser) -> None:
    spec = parser.parse("year:2023-2024").filters
    assert spec.modified_from == date(2023, 1, 1)
    assert spec.modified_to == date(2024, 12, 31)


@pytest.mark.parametrize("value", ["abc", "2024-2023", "24", "20240"])
def test_bad_year_values_are_rejected(parser: QueryParser, value: str) -> None:
    with pytest.raises(QueryError, match="year filter"):
        parser.parse(f"year:{value}")


def test_date_range_filter(parser: QueryParser) -> None:
    spec = parser.parse("date:2024-01-01..2024-03-31").filters
    assert spec.modified_from == date(2024, 1, 1)
    assert spec.modified_to == date(2024, 3, 31)


def test_single_day_filter(parser: QueryParser) -> None:
    spec = parser.parse("date:2024-02-10").filters
    assert spec.modified_from == spec.modified_to == date(2024, 2, 10)


@pytest.mark.parametrize(
    "value",
    ["2024-02-30", "2024-03-01..2024-02-01", "2024-1-1", "yesterday"],
)
def test_bad_date_values_are_rejected(parser: QueryParser, value: str) -> None:
    with pytest.raises(QueryError, match="date filter"):
        parser.parse(f"date:{value}")


def test_unknown_key_is_an_ordinary_word(parser: QueryParser) -> None:
    assert _texts(parser, "note:abc") == ["note:abc"]


def test_windows_path_without_filter_key_is_a_word(parser: QueryParser) -> None:
    query = parser.parse("D:\\Tai")
    assert query.filters == FilterSpec()
    assert [term.text for term in query.terms] == ["d:\\tai"]


def test_base_filters_are_kept_and_inline_filters_add(parser: QueryParser) -> None:
    base = FilterSpec(folder="D:\\Base", kinds=("pdf",))
    query = parser.parse("hợp type:docx year:2024", filters=base)
    assert query.filters.folder == "D:\\Base"
    assert query.filters.kinds == ("pdf", "docx")
    assert query.filters.modified_from == date(2024, 1, 1)


def test_inline_folder_replaces_base_folder(parser: QueryParser) -> None:
    base = FilterSpec(folder="D:\\Base")
    assert parser.parse("folder:E:\\Other", filters=base).filters.folder == "E:\\Other"


@pytest.mark.parametrize("text", _HOSTILE)
def test_hostile_input_parses_and_every_term_has_a_letter_or_digit(
    parser: QueryParser, text: str
) -> None:
    query = parser.parse(text)
    for term in query.terms:
        assert any(ch.isalnum() for ch in term.text), term.text


@pytest.mark.parametrize("text", _BAD_FILTER_WORDS)
def test_filter_word_without_a_valid_value_is_a_query_error(parser: QueryParser, text: str) -> None:
    with pytest.raises(QueryError):
        parser.parse(text)


def test_long_input_gives_one_term_per_word(parser: QueryParser) -> None:
    words = [f"tu{i}" for i in range(500)]
    assert len(parser.parse(" ".join(words)).terms) == 500
