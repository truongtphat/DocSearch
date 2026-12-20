"""What a search looked for: the groups of ``SearchExplanation`` for typed queries (M14-T07)."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from docsearch.domain.search_explain import MatchKind, SearchExplanation, explanation_to_dict
from docsearch.domain.search_spec import DEFAULT_MATCH, MatchType, SearchMode
from docsearch.search.explain import explain_query, typo_words, word_pieces
from docsearch.search.query import QueryParser
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer

PACKS = languages.builtin_registry().enabled(("vi", "en"))
NORMALIZER = Normalizer(PACKS)
FINANCE = FinanceTokenizer(PACKS)
PARSER = QueryParser(NORMALIZER, FINANCE, today=lambda: date(2024, 6, 1))
KEYS = ["words", "unaccented", "amounts", "dates", "codes", "ocr_variants"]


def explain(
    text: str, mode: SearchMode = SearchMode.NORMAL, match: MatchType = DEFAULT_MATCH
) -> SearchExplanation:
    query = PARSER.parse(text, mode=mode, match=match)
    return explain_query(query, word_pieces(text), FINANCE, NORMALIZER, typo_words)


def test_plain_word_is_a_word_only() -> None:
    assert explain("thanh") == SearchExplanation(words=("thanh",))


def test_accented_word_lists_its_accent_less_form() -> None:
    found = explain("thành")

    assert found.words == ("thành",)
    assert found.unaccented == ("thanh",)


def test_capitals_alone_do_not_add_an_unaccented_form() -> None:
    assert explain("Thanh").unaccented == ()


def test_amount_is_grouped_as_typed() -> None:
    found = explain("1.500.000")

    assert found == SearchExplanation(amounts=("1.500.000",))


def test_date_is_grouped_as_typed() -> None:
    assert explain("15/03/2024") == SearchExplanation(dates=("15/03/2024",))


def test_code_with_separators_is_one_code() -> None:
    found = explain("HĐ.01.XY1234567890")

    assert found == SearchExplanation(codes=("HĐ.01.XY1234567890",))


def test_amount_is_a_code_in_exact_mode_where_tokens_are_not_used() -> None:
    assert explain("1.500.000", mode=SearchMode.EXACT).amounts == ()


def test_quoted_phrase_is_one_word() -> None:
    assert explain('"hop dong"') == SearchExplanation(words=("hop dong",))


def test_quoted_amount_is_a_phrase_not_an_amount() -> None:
    assert explain('"1.500.000"').amounts == ()


def test_filter_words_are_not_in_the_explanation() -> None:
    assert explain("type:pdf year:2024 hop") == SearchExplanation(words=("hop",))


def test_folder_value_after_its_key_is_not_a_word() -> None:
    assert explain('folder:"D:\\Tai lieu" hop') == SearchExplanation(words=("hop",))


def test_ocr_variants_listed_only_in_fuzzy_mode() -> None:
    assert explain("hopdong", SearchMode.FUZZY, MatchType.ALL).ocr_variants == ("hopdong",)
    assert explain("hopdong").ocr_variants == ()


def test_short_words_and_phrases_have_no_ocr_variants() -> None:
    found = explain('hop "hop dong"', SearchMode.FUZZY, MatchType.ALL)

    assert found.ocr_variants == ()


def test_empty_query_is_empty() -> None:
    found = explain("")

    assert found == SearchExplanation()
    assert found.is_empty


def test_filter_only_query_is_empty() -> None:
    assert explain("type:pdf").is_empty


def test_explanation_is_frozen() -> None:
    found = explain("thanh")

    with pytest.raises(dataclasses.FrozenInstanceError):
        found.words = ()  # type: ignore[misc]  # frozen dataclass: the test checks the refusal


def test_dict_has_six_keys_in_order_even_when_empty() -> None:
    data = explanation_to_dict(SearchExplanation())

    assert list(data) == KEYS
    assert all(data[key] == [] for key in KEYS)


def test_dict_lists_the_groups() -> None:
    data = explanation_to_dict(explain("thành 15/03/2024"))

    assert data["words"] == ["thành"]
    assert data["unaccented"] == ["thanh"]
    assert data["dates"] == ["15/03/2024"]


def test_match_kind_values_are_the_wire_strings() -> None:
    assert [str(kind) for kind in MatchKind] == ["exact", "normalized"]
