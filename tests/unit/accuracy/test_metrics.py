"""Tests for accuracy metrics against hand-computed values (M0-T09)."""

from __future__ import annotations

import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import (
    Aggregate,
    Completeness,
    QueryScore,
    aggregate,
    aggregate_by_tag,
    cer,
    completeness,
    normalize_ws,
    score_query,
)

A1 = Location("a.pdf", 1)
A2 = Location("a.pdf", 2)
B1 = Location("b.pdf", 1)
C3 = Location("c.pdf", 3)
X1 = Location("x.pdf", 1)


def _query(
    expect: tuple[Location, ...] = (),
    must_not: tuple[Location, ...] = (),
    tags: frozenset[str] = frozenset(),
    qid: str = "q1",
) -> GoldenQuery:
    return GoldenQuery(
        id=qid,
        query="hop dong",
        expect=expect,
        must_not=must_not,
        options=QueryOptions(),
        tags=tags,
        author="test",
    )


def _score(qid: str, recall: float, precision: float = 1.0, violations: int = 0) -> QueryScore:
    return QueryScore(
        query_id=qid,
        recall=recall,
        precision=precision,
        page_accuracy=1.0,
        must_not_violations=violations,
        missed=(),
    )


# ---- text metrics -------------------------------------------------------------------------


def test_normalize_ws_collapses_and_strips() -> None:
    # "  a \t b\n\nc " -> runs collapse to single spaces, ends stripped -> "a b c"
    assert normalize_ws("  a \t b\n\nc ") == "a b c"


def test_cer_identical_is_zero() -> None:
    # 0 edits / 8 characters
    assert cer("hợp đồng", "hợp đồng") == 0.0


def test_cer_one_substitution() -> None:
    # "hợp đồng" is 8 characters: h ợ p _ đ ồ n g. "hop đồng" differs only at ợ -> o:
    # 1 substitution / 8 = 0.125
    assert cer("hợp đồng", "hop đồng") == 0.125


def test_cer_counts_accent_errors_in_short_word() -> None:
    # "hợp" is 3 characters, one substitution (ợ -> o) -> 1/3
    assert cer("hợp", "hop") == pytest.approx(1 / 3)


def test_cer_ignore_accents() -> None:
    # Same pair with accents folded: "hop đồng" -> "hop dong" on both sides -> 0 edits
    assert cer("hợp đồng", "hop đồng", ignore_accents=True) == 0.0


def test_cer_ignore_accents_still_counts_other_errors() -> None:
    # Folded: "hop dong" vs "hop dang": one substitution (o -> a) / 8 characters = 0.125
    assert cer("hợp đồng", "hop dang", ignore_accents=True) == 0.125


def test_cer_nfd_input_equals_nfc() -> None:
    # NFD splits each accented letter into base + combining marks; NFC normalisation makes the
    # two spellings identical, so the distance is 0 while the raw strings differ.
    nfc = unicodedata.normalize("NFC", "hợp đồng")
    nfd = unicodedata.normalize("NFD", "hợp đồng")
    assert nfc != nfd
    assert cer(nfc, nfd) == 0.0


def test_cer_whitespace_insensitive() -> None:
    # Both normalise to "a b": 0 edits / 3
    assert cer("a  b", "a\tb\n") == 0.0


def test_cer_empty_reference() -> None:
    assert cer("", "") == 0.0
    assert cer("", "x") == 1.0
    assert cer("   ", "") == 0.0


def test_cer_ignore_accents_folds_vietnamese_d() -> None:
    # "đ" is not decomposed by NFD, so it is mapped to "d" explicitly:
    # "đ" vs "d" with accents folded -> 0 edits; without folding -> 1 / 1 = 1.0
    assert cer("đ", "d", ignore_accents=True) == 0.0
    assert cer("đ", "d") == 1.0


# ---- search metrics -----------------------------------------------------------------------


def test_score_query_full_recall() -> None:
    # expected {A1, A2}, returned {A1, A2}: recall 2/2, precision 2/2, page accuracy 2/2
    score = score_query(_query(expect=(A1, A2)), [A1, A2])

    assert score.recall == 1.0
    assert score.precision == 1.0
    assert score.page_accuracy == 1.0
    assert score.must_not_violations == 0
    assert score.missed == ()


def test_score_query_partial() -> None:
    # expected {A1, A2, B1, C3} (4 pages); returned {A1, A2, B1, X1}: 3 hits + 1 extra.
    # recall = 3/4 = 0.75; precision = 3/4 = 0.75; missed = C3.
    # Page accuracy: applicable expected pages are in returned files a, b, c -> A1, A2, B1
    # (C3's file c was not returned, so it is not applicable); all 3 returned -> 3/3 = 1.0.
    score = score_query(_query(expect=(A1, A2, B1, C3)), [A1, A2, B1, X1])

    assert score.recall == 0.75
    assert score.precision == 0.75
    assert score.page_accuracy == 1.0
    assert score.missed == (C3,)


def test_page_accuracy_wrong_page() -> None:
    # Right file, wrong page: expected a.pdf p2, returned a.pdf p1.
    # recall = 0/1 = 0.0; precision = 0/1 = 0.0; page accuracy: a.pdf applicable, p2 not
    # returned -> 0/1 = 0.0.
    score = score_query(_query(expect=(A2,)), [A1])

    assert score.recall == 0.0
    assert score.page_accuracy == 0.0
    assert score.missed == (A2,)


def test_expected_page_none_covers_any_page() -> None:
    # A whole-file expectation (page None) is met by any returned page of that file:
    # recall 1/1; precision 1/1 (both returned pages are relevant); no page to check -> 1.0.
    score = score_query(_query(expect=(Location("a.pdf"),)), [A1, A2])

    assert score.recall == 1.0
    assert score.precision == 1.0
    assert score.page_accuracy == 1.0


def test_must_not_whole_file() -> None:
    # must_not names bad.pdf with no page: both of its returned pages violate it.
    # Violations = 2 (bad p1, bad p5); good p1 is the expected hit, so recall = 1/1.
    bad1 = Location("bad.pdf", 1)
    bad5 = Location("bad.pdf", 5)
    good = Location("good.pdf", 1)
    score = score_query(
        _query(expect=(good,), must_not=(Location("bad.pdf"),)),
        [bad1, bad5, good],
    )

    assert score.must_not_violations == 2
    assert score.recall == 1.0


def test_must_not_with_page_only_matches_that_page() -> None:
    # must_not is bad.pdf page 2; returned bad.pdf page 1 is not a violation: 0.
    score = score_query(
        _query(expect=(), must_not=(Location("bad.pdf", 2),)),
        [Location("bad.pdf", 1)],
    )

    assert score.must_not_violations == 0


def test_negative_query_empty_expect() -> None:
    # Negative query: nothing expected, nothing returned -> recall 1/1 (vacuous), precision 1.0.
    empty = score_query(_query(tags=frozenset({"negative"})), [])
    assert empty.recall == 1.0
    assert empty.precision == 1.0
    assert empty.must_not_violations == 0

    # Returning the forbidden file counts one violation (x.pdf page 1, whole-file must_not).
    leaky = score_query(
        _query(tags=frozenset({"negative"}), must_not=(Location("x.pdf"),)),
        [X1],
    )
    assert leaky.must_not_violations == 1
    assert leaky.recall == 1.0


def test_duplicates_counted_once() -> None:
    # expected {A1, B1}; returned A1, A1, B1, C3 -> unique returned {A1, B1, C3}.
    # Unique: recall 2/2 = 1.0; precision 2/3 (C3 is extra). If duplicates were counted,
    # precision would be 3/4 = 0.75, so the test distinguishes the two.
    score = score_query(_query(expect=(A1, B1)), [A1, A1, B1, C3])

    assert score.recall == 1.0
    assert score.precision == pytest.approx(2 / 3)


def test_empty_returned_has_full_precision_and_zero_recall() -> None:
    # Nothing returned: precision is 1.0 by convention; recall = 0/2 = 0.0.
    score = score_query(_query(expect=(A1, B1)), [])

    assert score.precision == 1.0
    assert score.recall == 0.0
    assert score.missed == (A1, B1)


# ---- aggregates ---------------------------------------------------------------------------


def test_aggregate_and_failed_ids() -> None:
    # Recall values 1.0, 0.5, 1.0 -> mean 2.5/3. Precision 1.0, 0.5, 1.0 -> mean 2.5/3.
    # q2 fails (recall < 1), q3 fails (violation). Violations total 1.
    scores = [
        _score("q1", recall=1.0),
        _score("q2", recall=0.5, precision=0.5),
        _score("q3", recall=1.0, violations=1),
    ]
    result = aggregate(scores)

    assert isinstance(result, Aggregate)
    assert result.count == 3
    assert result.recall == pytest.approx(2.5 / 3)
    assert result.precision == pytest.approx(2.5 / 3)
    assert result.must_not_violations == 1
    assert result.failed_ids == ("q2", "q3")


def test_aggregate_of_nothing_is_vacuous() -> None:
    result = aggregate([])

    assert result.count == 0
    assert result.recall == 1.0
    assert result.failed_ids == ()


def test_aggregate_by_tag() -> None:
    # q1 tags {accents}, q2 tags {accents, code}, q3 tags {code}.
    # accents: q1 recall 1.0, q2 recall 0.5 -> mean 0.75; failed q2.
    # code: q2 recall 0.5, q3 recall 1.0 -> mean 0.75; failed q2.
    # word: only q1 -> recall 1.0, no failures.
    queries = [
        _query(tags=frozenset({"accents", "word"}), qid="q1"),
        _query(tags=frozenset({"accents", "code"}), qid="q2"),
        _query(tags=frozenset({"code"}), qid="q3"),
    ]
    scores = [_score("q1", 1.0), _score("q2", 0.5), _score("q3", 1.0)]
    by_tag = aggregate_by_tag(queries, scores)

    assert set(by_tag) == {"accents", "code", "word"}
    assert by_tag["accents"].count == 2
    assert by_tag["accents"].recall == pytest.approx(0.75)
    assert by_tag["accents"].failed_ids == ("q2",)
    assert by_tag["code"].count == 2
    assert by_tag["code"].recall == pytest.approx(0.75)
    assert by_tag["word"].count == 1
    assert by_tag["word"].recall == 1.0
    assert by_tag["word"].failed_ids == ()


def test_aggregate_by_tag_requires_a_score_for_each_query() -> None:
    with pytest.raises(ValueError, match="q2"):
        aggregate_by_tag([_query(tags=frozenset({"code"}), qid="q2")], [])


# ---- completeness -------------------------------------------------------------------------


def test_completeness_detects_silent_skip() -> None:
    # 4 files: a, b indexed; c failed; d in neither set -> silent skip.
    # ratio = (2 indexed + 1 failed) / 4 = 0.75.
    result = completeness(["a.pdf", "b.pdf", "c.pdf", "d.pdf"], {"a.pdf", "b.pdf"}, {"c.pdf"})

    assert result == Completeness(total=4, indexed=2, failed=1, silent_skips=("d.pdf",))
    assert result.ratio == 0.75


def test_completeness_indexed_wins_over_failed() -> None:
    # a.pdf is in both sets: counted once as indexed, so indexed + failed = 1 of 1 -> ratio 1.0.
    result = completeness(["a.pdf"], {"a.pdf"}, {"a.pdf"})

    assert result.indexed == 1
    assert result.failed == 0
    assert result.ratio == 1.0


def test_completeness_of_empty_corpus_is_complete() -> None:
    result = completeness([], set(), set())

    assert result.total == 0
    assert result.ratio == 1.0
    assert result.silent_skips == ()


# ---- property -----------------------------------------------------------------------------

_locations = st.builds(
    Location,
    file=st.sampled_from(["a.pdf", "b.pdf", "c.pdf"]),
    page=st.one_of(st.none(), st.integers(min_value=1, max_value=5)),
)


@given(
    expect=st.lists(_locations, max_size=8),
    returned=st.lists(_locations, max_size=8),
    must_not=st.lists(_locations, max_size=3),
)
def test_recall_and_precision_stay_in_unit_interval(
    expect: list[Location], returned: list[Location], must_not: list[Location]
) -> None:
    score = score_query(
        _query(expect=tuple(expect), must_not=tuple(must_not)),
        returned,
    )

    assert 0.0 <= score.recall <= 1.0
    assert 0.0 <= score.precision <= 1.0
    assert 0.0 <= score.page_accuracy <= 1.0
    assert score.must_not_violations <= len(set(returned))
