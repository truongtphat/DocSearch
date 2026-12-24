"""Passage of a read field on a page (M15-T24): runs, the run to mark, and the boxes of a run.

Each line of rule 3 has its own test with an exact expected result. The texts are synthetic.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_fields import (
    FieldLevel,
    ReadField,
    TextSpan,
)
from docsearch.domain.preview import Highlight, WordBox
from docsearch.services.passage_words import (
    Passage,
    box_runs,
    char_runs,
    choose_run,
    document_passage,
    find_runs,
    passage_of,
    passage_tokens,
    word_spans,
)
from docsearch.text import languages
from docsearch.text.normalize import Normalizer

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
TOKENS = ("hop", "dong")


def _field(raw: str, *, page: int = 1, span: tuple[int, int] | None = None) -> ReadField:
    """A field with its span, or with a box only when ``span`` is None (no span to count from)."""
    return ReadField(
        name="party_name",
        raw=raw,
        value=raw,
        page=page,
        level=FieldLevel.SURE,
        span=None if span is None else TextSpan(*span),
        box=None if span is not None else Highlight(0.1, 0.1, 0.4, 0.2),
    )


def _box(text: str, x0: float = 0.0) -> WordBox:
    return WordBox(text, x0, 0.0, x0 + 10.0, 10.0)


# --- rule 3: which run is marked ---------------------------------------------------------------


def test_rule3_one_run_on_the_page_and_at_most_one_stored_is_marked() -> None:
    assert choose_run(Passage(TOKENS, wanted=None, stored=1), seen=1) == 0


def test_rule3_one_run_on_the_page_with_none_stored_page_is_marked() -> None:
    """A page that is not in the index has no stored runs: one run on the page is still marked."""
    assert choose_run(Passage(TOKENS, wanted=None, stored=0), seen=1) == 0


def test_rule3_same_number_of_runs_marks_the_wanted_run() -> None:
    assert choose_run(Passage(TOKENS, wanted=1, stored=3), seen=3) == 1


def test_rule3_same_number_of_runs_without_a_span_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=None, stored=2), seen=2) is None


def test_rule3_different_number_of_runs_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=0, stored=3), seen=2) is None


def test_rule3_fewer_runs_on_the_page_than_stored_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=0, stored=2), seen=1) is None


def test_rule3_no_span_and_several_runs_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=None, stored=2), seen=2) is None


def test_rule3_page_not_in_the_index_and_several_runs_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=0, stored=0), seen=2) is None


def test_rule3_no_run_on_the_page_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=0, stored=0), seen=0) is None


def test_rule3_wanted_number_outside_the_runs_gives_no_mark() -> None:
    assert choose_run(Passage(TOKENS, wanted=2, stored=2), seen=2) is None


# --- rule 1: the passage ------------------------------------------------------------------------


def test_passage_is_the_raw_text_in_search_form() -> None:
    assert passage_tokens("Hợp đồng", NORMALIZER) == ("hop", "dong")


def test_passage_of_upper_case_and_accents_matches_the_plain_stored_text() -> None:
    assert passage_tokens("HỢP ĐỒNG", NORMALIZER) == TOKENS
    assert char_runs("hop dong so 7", TOKENS) == [(0, 8)]


def test_passage_with_only_punctuation_is_empty() -> None:
    assert passage_tokens(" ,.- ", NORMALIZER) == ()


def test_empty_passage_has_no_runs_and_no_mark() -> None:
    field = _field("...", span=(0, 3))
    passage = passage_of(field, "... abc", NORMALIZER)
    assert passage.tokens == ()
    assert choose_run(passage, seen=0) is None


def test_punctuation_stuck_to_a_number_is_not_part_of_the_passage() -> None:
    field = _field("5555555555,", span=(5, 16))
    assert passage_tokens("5555555555,", NORMALIZER) == ("5555555555",)
    passage = passage_of(field, "tien 5555555555 va", NORMALIZER)
    assert passage.stored == 1
    assert choose_run(passage, seen=1) == 0


def test_a_passage_over_a_line_break_is_one_run_across_the_break() -> None:
    assert passage_tokens("Hợp\nđồng", NORMALIZER) == TOKENS
    assert char_runs("hop dong", TOKENS) == [(0, 8)]


# --- the offsets of the stored text -------------------------------------------------------------


def test_word_spans_give_the_offsets_of_every_word_in_order() -> None:
    assert word_spans("ab, cd.e") == [(0, 2), (4, 6), (7, 8)]


def test_passage_counts_the_runs_that_start_before_the_span() -> None:
    unit = "hop dong x hop dong"
    assert passage_of(_field("hợp đồng", span=(11, 19)), unit, NORMALIZER).wanted == 1
    assert passage_of(_field("hợp đồng", span=(0, 8)), unit, NORMALIZER).wanted == 0
    assert passage_of(_field("hợp đồng", span=(0, 8)), unit, NORMALIZER).stored == 2


def test_passage_without_a_span_has_no_wanted_number() -> None:
    passage = passage_of(_field("hợp đồng", span=None, page=1), "hop dong", NORMALIZER)
    assert passage.wanted is None
    assert passage.stored == 1


def test_passage_on_a_page_not_in_the_index_stores_nothing() -> None:
    passage = passage_of(_field("hợp đồng", span=(0, 8)), "", NORMALIZER)
    assert (passage.wanted, passage.stored) == (0, 0)


def test_overlapping_runs_are_counted_once_on_the_search_text() -> None:
    assert find_runs(["hop", "hop", "hop"], ("hop", "hop")) == [(0, 2)]


def test_overlapping_runs_are_counted_once_and_the_search_goes_on_after_them() -> None:
    assert find_runs(["a", "b", "a", "b", "a"], ("a", "b")) == [(0, 2), (2, 4)]


def test_overlap_rule_is_the_same_on_the_stored_text() -> None:
    passage = passage_of(_field("hop hop", span=(0, 6)), "hop hop hop", NORMALIZER)
    assert passage.stored == 1
    assert passage.wanted == 0


# --- rule 2: the boxes of a run ----------------------------------------------------------------


def test_a_run_across_two_boxes_marks_both_boxes() -> None:
    boxes = (_box("Hợp"), _box("đồng", x0=20.0))
    passage = Passage(TOKENS, wanted=None, stored=1)
    assert box_runs(boxes, passage, NORMALIZER) == [(0, 1)]


def test_a_box_with_two_words_is_marked_when_the_run_covers_both_words() -> None:
    boxes = (_box("Hợp đồng"), _box("so", x0=20.0))
    passage = Passage(TOKENS, wanted=None, stored=1)
    assert box_runs(boxes, passage, NORMALIZER) == [(0,)]


def test_a_box_with_two_words_is_not_marked_when_the_run_covers_one_word() -> None:
    boxes = (_box("so hop"), _box("dong", x0=30.0))
    passage = Passage(("hop", "dong"), wanted=None, stored=1)
    assert box_runs(boxes, passage, NORMALIZER) == [None]


def test_only_whole_runs_are_marked_a_single_word_of_the_passage_is_not() -> None:
    boxes = (_box("hop"), _box("so"), _box("hop"))
    passage = Passage(TOKENS, wanted=None, stored=0)
    assert box_runs(boxes, passage, NORMALIZER) == []


def test_runs_on_the_page_are_counted_by_their_boxes() -> None:
    boxes = (_box("hop"), _box("dong"), _box("x"), _box("hop"), _box("dong"))
    passage = Passage(TOKENS, wanted=1, stored=2)
    assert box_runs(boxes, passage, NORMALIZER) == [(0, 1), (3, 4)]


# --- rule 3 with the totals of a Word document -------------------------------------------------


def test_document_passage_numbers_the_runs_of_the_units_before() -> None:
    forms = ["hop dong", "khong", "so hop dong"]
    field = _field("hợp đồng", page=3, span=(3, 11))
    passage = document_passage(field, forms, NORMALIZER)
    assert passage.wanted == 1 + 0
    assert passage.stored == 1 + 0 + 1


def test_document_passage_of_the_first_unit_counts_no_run_before() -> None:
    forms = ["hop dong", "hop dong"]
    passage = document_passage(_field("hợp đồng", page=1, span=(0, 8)), forms, NORMALIZER)
    assert (passage.wanted, passage.stored) == (0, 2)


def test_document_passage_without_a_span_has_no_wanted_number() -> None:
    passage = document_passage(_field("hợp đồng", page=2), ["x", "hop dong"], NORMALIZER)
    assert passage.wanted is None
    assert passage.stored == 1


def test_document_passage_of_a_unit_outside_the_index_stores_what_the_others_hold() -> None:
    passage = document_passage(_field("hợp đồng", page=5, span=(0, 8)), ["hop dong"], NORMALIZER)
    assert (passage.wanted, passage.stored) == (1, 1)


@pytest.mark.parametrize("raw", ["hop dong", "HỢP ĐỒNG", "hợp  đồng"])
def test_passage_is_the_same_for_any_accents_case_or_spacing(raw: str) -> None:
    assert passage_tokens(raw, NORMALIZER) == TOKENS
