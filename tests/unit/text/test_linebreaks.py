"""Tests for joining line-break hyphens (text/linebreaks.py)."""

from __future__ import annotations

import pytest

from docsearch.text.linebreaks import join_hyphenated_lines


def test_vietnamese_word_split_by_hyphen_is_joined() -> None:
    lines = ["Bên B có trách nhiệm thanh to-", "án đầy đủ."]
    assert join_hyphenated_lines(lines) == ["Bên B có trách nhiệm thanh toán đầy đủ."]


def test_english_word_split_by_hyphen_is_joined() -> None:
    assert join_hyphenated_lines(["Please review the attach-", "ed invoice."]) == [
        "Please review the attached invoice."
    ]


def test_chain_of_split_words_joins_into_one_line() -> None:
    assert join_hyphenated_lines(["abc-", "def-", "ghi"]) == ["abcdefghi"]


def test_hyphen_before_a_capital_or_digit_is_kept() -> None:
    lines = ["Mã số 2023-", "12 trang.", "Công ty A-", "Bốn"]
    assert join_hyphenated_lines(lines) == lines


def test_hyphen_inside_a_line_is_kept() -> None:
    assert join_hyphenated_lines(["Hóa đơn số 0001-234 ngày"]) == ["Hóa đơn số 0001-234 ngày"]


@pytest.mark.parametrize(
    "lines",
    [
        ["-", "abc"],
        [" -", "abc"],
        ["số 12 -", "abc"],
        ["abc-", ""],
        ["abc-", " def"],
    ],
    ids=["bare_hyphen", "space_hyphen_start", "space_before_hyphen", "empty_next", "space_next"],
)
def test_non_word_hyphens_are_kept(lines: list[str]) -> None:
    assert join_hyphenated_lines(lines) == lines


def test_lines_without_hyphens_are_unchanged_and_in_order() -> None:
    lines = ["Dòng một", "Dòng hai", "", "Dòng bốn"]
    assert join_hyphenated_lines(lines) == lines


def test_empty_input_gives_empty_output() -> None:
    assert join_hyphenated_lines([]) == []
