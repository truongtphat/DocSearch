"""Query words and the word boxes to mark in a preview (M8-T14, ``preview_words``).

Fictional text only. The normaliser is the one the packs ship, so the expected values are the
search forms the index stores (accents removed, lower case).
"""

from __future__ import annotations

from docsearch.domain.preview import WordBox
from docsearch.services.preview_words import Wanted, marked_boxes, wanted_from_query
from docsearch.text import languages
from docsearch.text.normalize import Normalizer

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))


def _boxes(*texts: str) -> list[WordBox]:
    """One box per text, placed left to right on a line."""
    return [
        WordBox(text=text, x0=float(index), y0=0.0, x1=float(index) + 1.0, y1=1.0)
        for index, text in enumerate(texts)
    ]


def test_quoted_phrase_is_one_sequence() -> None:
    wanted = wanted_from_query(['"hợp đồng"'], NORMALIZER)
    assert wanted == Wanted(frozenset(), frozenset({("hop", "dong")}))


def test_code_with_separators_is_one_sequence() -> None:
    wanted = wanted_from_query(["ABC-123"], NORMALIZER)
    assert wanted == Wanted(frozenset(), frozenset({("abc", "123")}))


def test_plain_words_are_single_words() -> None:
    wanted = wanted_from_query(["hợp", "thuế"], NORMALIZER)
    assert wanted == Wanted(frozenset({"hop", "thue"}), frozenset())


def test_phrase_is_marked_only_where_its_words_are_adjacent() -> None:
    # The phrase appears twice: once with another box between its words, once adjacent.
    boxes = _boxes("hợp", "thuế", "đồng", "hợp", "đồng")
    wanted = wanted_from_query(['"hợp đồng"'], NORMALIZER)
    assert marked_boxes(boxes, wanted, NORMALIZER) == {3, 4}


def test_plain_word_is_marked_in_every_box_it_appears() -> None:
    boxes = _boxes("thuế", "hợp", "thuế")
    wanted = wanted_from_query(["thuế"], NORMALIZER)
    assert marked_boxes(boxes, wanted, NORMALIZER) == {0, 2}


def test_no_match_marks_nothing() -> None:
    boxes = _boxes("hợp", "đồng")
    wanted = wanted_from_query(["ABC-123"], NORMALIZER)
    assert marked_boxes(boxes, wanted, NORMALIZER) == set()
