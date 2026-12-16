"""Tests of the test-only number to Vietnamese words speller (M13-T02)."""

from __future__ import annotations

import pytest

from docsearch_testkit.vi_number_speller import MAX_VALUE, spell

FIXED_CASES: tuple[tuple[int, str], ...] = (
    (0, "không"),
    (1, "một"),
    (4, "bốn"),
    (5, "năm"),
    (10, "mười"),
    (14, "mười bốn"),
    (15, "mười lăm"),
    (20, "hai mươi"),
    (21, "hai mươi mốt"),
    (24, "hai mươi tư"),
    (25, "hai mươi lăm"),
    (34, "ba mươi tư"),
    (100, "một trăm"),
    (101, "một trăm linh một"),
    (105, "một trăm linh năm"),
    (110, "một trăm mười"),
    (1005, "một nghìn không trăm linh năm"),
    (1010, "một nghìn không trăm mười"),
    (1100, "một nghìn một trăm"),
    (10000, "mười nghìn"),
    (1000000, "một triệu"),
    (1200000, "một triệu hai trăm nghìn"),
    (1000001, "một triệu không trăm linh một"),
    (1000000000, "một tỷ"),
    (
        999999999999,
        "chín trăm chín mươi chín tỷ chín trăm chín mươi chín triệu "
        "chín trăm chín mươi chín nghìn chín trăm chín mươi chín",
    ),
)


def test_table_of_fixed_cases_is_spelled_exactly() -> None:
    assert len(FIXED_CASES) == 25
    for number, words in FIXED_CASES:
        assert spell(number) == words, number


def test_zero_to_nine_hundred_has_no_gaps_or_empty_words() -> None:
    for number in range(1000):
        words = spell(number)
        assert words
        assert words == words.strip()
        assert "  " not in words


def test_out_of_range_values_are_refused() -> None:
    assert spell(MAX_VALUE) == FIXED_CASES[-1][1]
    with pytest.raises(ValueError):
        spell(-1)
    with pytest.raises(ValueError):
        spell(MAX_VALUE + 1)


def test_only_ints_are_accepted() -> None:
    with pytest.raises(ValueError):
        spell(True)
    with pytest.raises(ValueError):
        spell(1.5)  # type: ignore[arg-type]  # deliberate: the speller must refuse floats
