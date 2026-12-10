"""Snippets and highlight spans on the original text, with accents and NFD input (M2-T10)."""

from __future__ import annotations

import unicodedata

from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import (
    LEAD_CHARS,
    SNIPPET_WIDTH,
    build_snippet,
    find_spans,
    query_words,
    split_terms,
    words_containing,
    words_with_prefix,
)

PACKS = languages.builtin_registry().enabled(("vi", "en"))
NORMALIZER = Normalizer(PACKS)
BODY = "Bên A đồng ý cho Bên B thuê căn nhà theo hợp đồng thuê nhà số 15/2024."


def _search_form(text: str) -> str:
    return NORMALIZER.normalize_for_search(text)


def _slices(snippet_text: str, highlights: tuple[tuple[int, int], ...]) -> list[str]:
    return [snippet_text[start:end] for start, end in highlights]


def test_query_words_split_phrases_into_words() -> None:
    assert query_words(["hop dong", "thue"]) == frozenset({"hop", "dong", "thue"})


def test_query_words_drop_punctuation() -> None:
    assert query_words(["15/03/2024"]) == frozenset({"15", "03", "2024"})


def test_highlights_point_at_accented_words_of_a_phrase() -> None:
    snippet = build_snippet(BODY, _search_form(BODY), query_words(["hop dong"]))
    assert snippet.text == BODY
    assert _slices(snippet.text, snippet.highlights) == ["đồng", "hợp", "đồng"]


def test_highlights_are_whole_words_only() -> None:
    text = "hop dong va shophop hop"
    snippet = build_snippet(text, _search_form(text), query_words(["hop"]))
    assert snippet.highlights == ((0, 3), (20, 23))


def test_nfd_original_gives_nfc_text_with_correct_positions() -> None:
    nfd = unicodedata.normalize("NFD", BODY)
    assert len(nfd) != len(BODY)
    search = _search_form(BODY)  # the index stores the search form of the NFC text
    snippet = build_snippet(nfd, search, query_words(["hop dong"]))
    assert snippet.text == unicodedata.normalize("NFC", BODY)
    assert _slices(snippet.text, snippet.highlights) == ["đồng", "hợp", "đồng"]


def test_exact_view_keeps_accents_so_only_accented_words_are_marked() -> None:
    text = "hop dong va hợp đồng"
    exact_view = NORMALIZER.normalize_for_search(text, keep_accents=True)
    snippet = build_snippet(text, exact_view, query_words(["hợp đồng"]))
    assert _slices(snippet.text, snippet.highlights) == ["hợp", "đồng"]
    assert snippet.highlights[0][0] == text.index("hợp")


def test_no_words_gives_leading_snippet_without_highlight() -> None:
    text = "Tong cong thanh toan cuoi ky " * 10
    snippet = build_snippet(text, _search_form(text), query_words([]))
    assert snippet.highlights == ()
    assert snippet.text == text[:SNIPPET_WIDTH]


def test_long_text_window_contains_the_match_near_its_start() -> None:
    filler = "noi dung " * 60
    text = filler + "hợp đồng thuê nhà " + filler
    snippet = build_snippet(text, _search_form(text), query_words(["hop dong"]))
    assert len(snippet.text) <= SNIPPET_WIDTH
    assert _slices(snippet.text, snippet.highlights) == ["hợp", "đồng"]
    first_start = snippet.highlights[0][0]
    assert 0 <= first_start <= LEAD_CHARS


def test_window_is_cut_at_spaces_not_inside_words() -> None:
    text = "a" * 30 + " hop dong " + "b" * 200
    snippet = build_snippet(text, _search_form(text), query_words(["hop", "dong"]))
    assert snippet.text == "a" * 30 + " hop dong"
    assert _slices(snippet.text, snippet.highlights) == ["hop", "dong"]


def test_window_starts_at_a_word_when_the_match_is_far_in() -> None:
    text = "x" * 50 + " hop dong"
    snippet = build_snippet(text, _search_form(text), query_words(["hop"]))
    assert snippet.text == "hop dong"
    assert _slices(snippet.text, snippet.highlights) == ["hop"]


def test_newlines_and_tabs_become_spaces_and_length_is_kept() -> None:
    text = "dong ho\nkhong\tlien quan hop\ndong"
    snippet = build_snippet(text, _search_form(text), query_words(["hop dong"]))
    assert "\n" not in snippet.text
    assert "\t" not in snippet.text
    assert len(snippet.text) == len(text)
    assert _slices(snippet.text, snippet.highlights) == ["dong", "hop", "dong"]


def test_mismatched_search_form_gives_no_highlight() -> None:
    snippet = build_snippet("hợp đồng", "hop", query_words(["hop"]))
    assert snippet.highlights == ()
    assert snippet.text == "hợp đồng"


def test_find_spans_returns_text_order() -> None:
    assert find_spans("hop a dong b hop", frozenset({"hop"})) == [(0, 3), (13, 16)]


def test_empty_original_gives_empty_snippet() -> None:
    snippet = build_snippet("", "", query_words(["hop"]))
    assert snippet.text == ""
    assert snippet.highlights == ()


def test_code_is_marked_as_one_span_not_as_pieces() -> None:
    text = "So 01 va 05 la so. Ma HĐ.01.XY1234567890.05.010124 hop le."
    words, sequences = split_terms(["hd.01.xy1234567890.05.010124"])
    assert words == frozenset()
    snippet = build_snippet(text, _search_form(text), words, sequences=sequences)
    assert [snippet.text[a:b] for a, b in snippet.highlights] == ["HĐ.01.XY1234567890.05.010124"]


def test_phrase_is_marked_only_where_its_words_are_together() -> None:
    text = "hop va dong. hop dong moi"
    words, sequences = split_terms(["hop dong"])
    assert find_spans(text, words, sequences) == [(13, 21)]


# --- Prefix and contains highlights (M11-T01) ---


def test_words_with_prefix_marks_whole_words_starting_with_the_prefix() -> None:
    search = _search_form("thanh toán tiền thuê, thanh lý, mã thanhxuan")
    assert words_with_prefix(search, ["thanh"]) == frozenset({"thanh", "thanhxuan"})


def test_words_with_prefix_ignores_words_that_only_contain_it() -> None:
    search = _search_form("hop dong thue nha")
    assert words_with_prefix(search, ["ong"]) == frozenset()


def test_words_with_prefix_ignores_empty_prefixes() -> None:
    assert words_with_prefix("hop dong", [""]) == frozenset()


def test_words_containing_marks_whole_words_with_the_part_inside() -> None:
    search = _search_form("Mã HD2024-0015 và số 0150")
    assert words_containing(search, ["0015"]) == frozenset({"0015"})
    assert words_containing(search, ["hd2024"]) == frozenset({"hd2024"})


def test_words_containing_skips_parts_with_a_space() -> None:
    search = _search_form("hop dong thue")
    assert words_containing(search, ["hop dong"]) == frozenset()


def test_contains_highlight_marks_the_word_that_holds_the_part() -> None:
    original = "Mã HD2024-0015 đã ký"
    search = _search_form(original)
    spans = find_spans(search, words_containing(search, ["0015"]))
    snippet = build_snippet(original, search, words_containing(search, ["0015"]))
    assert spans == [(search.index("0015"), search.index("0015") + 4)]
    marked = [snippet.text[start:end] for start, end in snippet.highlights]
    assert marked == ["0015"]


def test_prefix_highlight_marks_every_word_with_the_prefix() -> None:
    original = "Thanh toán tiền thuê; thanh lý hợp đồng"
    search = _search_form(original)
    words = frozenset({"thanh"}) | words_with_prefix(search, ["thanh"])
    snippet = build_snippet(original, search, words)
    marked = [snippet.text[start:end].lower() for start, end in snippet.highlights]
    assert marked == ["thanh", "thanh"]
