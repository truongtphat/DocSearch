"""Behaviour tests for the query parser: words, phrases, filters, finance tokens (M2-T09).

All sample text is synthetic. Ambiguous numbers are read with the Vietnamese pack first.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from datetime import date

import pytest

from docsearch.domain import search_spec
from docsearch.search import errors
from docsearch.search.query import (
    FilterSpec,
    MatchType,
    Period,
    Query,
    QueryError,
    QueryParser,
    SearchMode,
    Term,
)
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
    return [term.text for term in parser.parse(text, match=MatchType.ALL).terms]


def test_plain_words_become_separate_terms(parser: QueryParser) -> None:
    query = parser.parse("Hợp đồng thuê nhà", match=MatchType.ALL)
    assert [term.text for term in query.terms] == ["hop", "dong", "thue", "nha"]
    assert not any(term.phrase for term in query.terms)
    assert query.mode is SearchMode.NORMAL


def test_decomposed_vietnamese_gives_the_same_terms(parser: QueryParser) -> None:
    decomposed = unicodedata.normalize("NFD", "Hợp đồng thuê nhà")
    assert _texts(parser, decomposed) == _texts(parser, "Hợp đồng thuê nhà")


def test_quoted_phrase_is_one_phrase_term(parser: QueryParser) -> None:
    query = parser.parse('"hợp đồng" nhà', match=MatchType.ALL)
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
    query = parser.parse("Hợp 2024", mode=SearchMode.EXACT, match=MatchType.ALL)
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
    assert len(parser.parse(" ".join(words), match=MatchType.ALL).terms) == 500


# --- Match types (M11-T01, D-080). All sample text is invented. ---

_NO_FINANCE_TYPES = (MatchType.PREFIX, MatchType.CONTAINS)


def test_default_parse_is_phrase_and_all_words_keeps_the_finance_tokens(
    parser: QueryParser,
) -> None:
    text = "hop dong 1.500.000 type:pdf"
    default = parser.parse(text)
    explicit = parser.parse(text, match=MatchType.ALL)
    assert default.match is MatchType.PHRASE
    assert [term.phrase for term in default.terms] == [True]  # the words joined (D-093)
    assert explicit.match is MatchType.ALL
    assert explicit.terms[-1].tokens  # the finance value is still expanded with All words


def test_any_keeps_the_finance_tokens(parser: QueryParser) -> None:
    text = "1.500.000 thue"
    any_query = parser.parse(text, match=MatchType.ANY)
    assert any_query.match is MatchType.ANY
    assert any_query.terms == parser.parse(text, match=MatchType.ALL).terms
    assert any_query.terms[0].tokens


def test_phrase_joins_every_word_into_one_phrase_and_keeps_filters(parser: QueryParser) -> None:
    query = parser.parse('hop dong "thue nha" type:pdf', match=MatchType.PHRASE)
    assert query.terms == (Term(text="hop dong thue nha", phrase=True),)
    assert query.filters.kinds == ("pdf",)


def test_phrase_with_one_word_keeps_the_word(parser: QueryParser) -> None:
    # D-093: a phrase of one word is that word, so it is not a phrase term and keeps its tokens.
    query = parser.parse("Thuê", match=MatchType.PHRASE)
    assert query.terms == (Term(text="thue"),)


def test_phrase_with_one_word_keeps_finance_tokens(parser: QueryParser) -> None:
    (term,) = parser.parse("1.500.000", match=MatchType.PHRASE).terms
    assert term.text == "1.500.000"
    assert term.tokens == ("amt1500000",)


def test_quoted_single_phrase_stays_a_phrase(parser: QueryParser) -> None:
    (term,) = parser.parse('"thue nha"', match=MatchType.PHRASE).terms
    assert term == Term(text="thue nha", phrase=True)


def test_default_is_phrase_for_two_words(parser: QueryParser) -> None:
    query = parser.parse("hop dong")
    assert query.match is MatchType.PHRASE
    assert query.terms == (Term(text="hop dong", phrase=True),)


def test_phrase_with_only_filters_has_no_terms(parser: QueryParser) -> None:
    assert parser.parse("type:pdf", match=MatchType.PHRASE).is_empty


def test_prefix_marks_unquoted_words_and_keeps_quoted_phrases(parser: QueryParser) -> None:
    query = parser.parse('thanh "thue nha"', match=MatchType.PREFIX)
    assert query.terms == (
        Term(text="thanh", prefix=True),
        Term(text="thue nha", phrase=True),
    )


def test_prefix_refuses_a_one_letter_word(parser: QueryParser) -> None:
    with pytest.raises(QueryError) as caught:
        parser.parse("a thanh", match=MatchType.PREFIX)
    assert str(caught.value) == "'starts with' needs at least 2 letters per word"


def test_prefix_accepts_two_letters(parser: QueryParser) -> None:
    assert parser.parse("hd", match=MatchType.PREFIX).terms == (Term(text="hd", prefix=True),)


def test_contains_refuses_a_two_character_word(parser: QueryParser) -> None:
    with pytest.raises(QueryError) as caught:
        parser.parse("ab", match=MatchType.CONTAINS)
    assert str(caught.value) == "'contains' needs at least 3 characters per word"


def test_contains_refuses_a_short_quoted_phrase(parser: QueryParser) -> None:
    with pytest.raises(QueryError):
        parser.parse('"ab"', match=MatchType.CONTAINS)


def test_contains_accepts_three_characters_without_accents(parser: QueryParser) -> None:
    query = parser.parse("Hợp", match=MatchType.CONTAINS)
    assert query.terms == (Term(text="hop"),)


def test_contains_with_exact_mode_is_refused(parser: QueryParser) -> None:
    with pytest.raises(QueryError) as caught:
        parser.parse("abc", mode=SearchMode.EXACT, match=MatchType.CONTAINS)
    assert str(caught.value) == (
        "'contains' ignores accents; it cannot be combined with exact accents"
    )


@pytest.mark.parametrize("match", [MatchType.ANY, MatchType.PHRASE, MatchType.PREFIX])
def test_fuzzy_mode_is_refused_with_other_match_types(
    parser: QueryParser, match: MatchType
) -> None:
    with pytest.raises(QueryError) as caught:
        parser.parse("abc", mode=SearchMode.FUZZY, match=match)
    assert str(caught.value) == "OCR typo matching works only with 'all words'"


def test_fuzzy_mode_is_allowed_with_all_words(parser: QueryParser) -> None:
    assert parser.parse("abc", mode=SearchMode.FUZZY, match=MatchType.ALL).mode is SearchMode.FUZZY


@pytest.mark.parametrize("match", _NO_FINANCE_TYPES)
def test_finance_values_are_not_expanded_for_phrase_prefix_contains(
    parser: QueryParser, match: MatchType
) -> None:
    query = parser.parse("1.500.000", match=match)
    assert query.terms
    assert all(not term.tokens for term in query.terms)


@pytest.mark.parametrize("match", list(MatchType))
def test_filters_are_parsed_the_same_for_every_match_type(
    parser: QueryParser, match: MatchType
) -> None:
    query = parser.parse("abcd type:pdf year:2024", match=match)
    assert query.filters.kinds == ("pdf",)
    assert query.filters.modified_from is not None
    assert query.match is match


def test_query_carries_match_type_with_phrase_as_default(parser: QueryParser) -> None:
    bare = Query(terms=(Term(text="a"),), filters=FilterSpec(), mode=SearchMode.NORMAL)
    assert bare.match is MatchType.PHRASE


def _parser_with_today(today: Callable[[], date]) -> QueryParser:
    packs = builtin_registry().enabled(("vi", "en"))
    return QueryParser(Normalizer(packs), FinanceTokenizer(packs), today=today)


def _no_clock() -> date:
    raise AssertionError("the clock must not be read for this query")


def test_date_period_uses_the_injected_today() -> None:
    parser = _parser_with_today(lambda: date(2024, 10, 1))
    query = parser.parse("hop dong date:last-quarter")
    assert query.filters.modified_from == date(2024, 7, 1)
    assert query.filters.modified_to == date(2024, 9, 30)
    assert query.terms == parser.parse("hop dong").terms


def test_date_quarter_filter_with_words(parser: QueryParser) -> None:
    query = parser.parse("thue date:2024-Q1 type:pdf")
    assert query.filters.modified_from == date(2024, 1, 1)
    assert query.filters.modified_to == date(2024, 3, 31)
    assert query.filters.kinds == ("pdf",)
    assert [term.text for term in query.terms] == ["thue"]


def test_parse_without_date_never_calls_today() -> None:
    parser = _parser_with_today(_no_clock)
    spec = parser.parse("hop dong year:2024").filters
    assert spec.modified_from == date(2024, 1, 1)
    assert spec.modified_to == date(2024, 12, 31)


def test_query_error_still_importable_from_query() -> None:
    assert QueryError is errors.QueryError
    assert Period is search_spec.Period
