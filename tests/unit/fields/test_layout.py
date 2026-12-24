"""Layout helper (M15-T12): word boxes to lines and cells, and the value beside or below a label.

The page is built from word boxes of 10 points height; a word is 6 points per character wide and
words of a row are 6 points apart unless a test says otherwise. Names are fictional and the tax
codes fail the official checksum on purpose. No I/O.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Sequence

import pytest

from docsearch.domain.preview import WordBox
from docsearch.fields.layout import (
    LayoutCell,
    LayoutLine,
    group_lines,
    split_cells,
)
from docsearch.fields.layout_labels import LabelledValue, values_of

HEIGHT = 10.0
CHAR_WIDTH = 6.0
WORD_GAP = 6.0
TAX_CODE_LEFT = "1111111111"
TAX_CODE_RIGHT = "3333333333"


def _word(text: str, x: float, y: float, height: float = HEIGHT) -> WordBox:
    return WordBox(text=text, x0=x, y0=y, x1=x + CHAR_WIDTH * len(text), y1=y + height)


def _row(y: float, x: float, *texts: str) -> list[WordBox]:
    """Words of one row, left to right, starting at ``x``, ``WORD_GAP`` apart."""
    boxes: list[WordBox] = []
    for text in texts:
        boxes.append(_word(text, x, y))
        x += CHAR_WIDTH * len(text) + WORD_GAP
    return boxes


def _page_two_columns() -> list[WordBox]:
    """Seller and buyer side by side, the same label on both sides."""
    return [
        *_row(10, 10, "Tax", "code:", TAX_CODE_LEFT),
        *_row(10, 300, "Tax", "code:", TAX_CODE_RIGHT),
        *_row(30, 10, "Seller:", "Northwind"),
        *_row(30, 300, "Buyer:", "Contoso"),
    ]


def _texts(values: Sequence[LabelledValue]) -> list[str]:
    return [value.cell.text for value in values]


def _rotate(words: Sequence[WordBox], degrees: float) -> list[WordBox]:
    """Turn each word box about the origin; a box keeps its size and turns its centre."""
    angle = math.radians(degrees)
    turned: list[WordBox] = []
    for box in words:
        cx = (box.x0 + box.x1) / 2
        cy = (box.y0 + box.y1) / 2
        nx = cx * math.cos(angle) - cy * math.sin(angle)
        ny = cx * math.sin(angle) + cy * math.cos(angle)
        width = box.x1 - box.x0
        height = box.y1 - box.y0
        turned.append(
            WordBox(
                text=box.text,
                x0=nx - width / 2,
                y0=ny - height / 2,
                x1=nx + width / 2,
                y1=ny + height / 2,
            )
        )
    return turned


# Lines and cells


def test_words_of_one_row_form_one_line_left_to_right() -> None:
    lines = group_lines(_row(10, 10, "Seller:", "Northwind", "Ltd"))
    assert len(lines) == 1
    assert [box.text for box in lines[0].words] == ["Seller:", "Northwind", "Ltd"]


def test_two_lines_of_normal_spacing_do_not_merge() -> None:
    words = [*_row(10, 10, "Seller:", "Northwind"), *_row(30, 10, "Address:", "Hanoi")]
    lines = group_lines(words)
    assert [[box.text for box in line.words] for line in lines] == [
        ["Seller:", "Northwind"],
        ["Address:", "Hanoi"],
    ]


def test_lines_come_top_to_bottom_whatever_the_input_order() -> None:
    words = [*_row(50, 10, "Third"), *_row(10, 10, "First"), *_row(30, 10, "Second")]
    lines = group_lines(words)
    assert [line.words[0].text for line in lines] == ["First", "Second", "Third"]


def test_a_gap_wider_than_one_and_a_half_heights_starts_a_new_cell() -> None:
    line = group_lines(_page_two_columns())[0]
    cells = split_cells(line)
    assert [cell.text for cell in cells] == [
        f"Tax code: {TAX_CODE_LEFT}",
        f"Tax code: {TAX_CODE_RIGHT}",
    ]


def test_cell_box_and_confidence_come_from_its_words() -> None:
    words = [
        WordBox(text="Tax", x0=10.0, y0=12.0, x1=28.0, y1=22.0, confidence=90.0),
        WordBox(text="code:", x0=34.0, y0=10.0, x1=64.0, y1=20.0, confidence=70.0),
        WordBox(text="1111111111", x0=70.0, y0=11.0, x1=130.0, y1=21.0, confidence=None),
    ]
    cell = split_cells(LayoutLine(words=tuple(words)))[0]
    assert (cell.x0, cell.y0, cell.x1, cell.y1) == (10.0, 10.0, 130.0, 22.0)
    assert cell.confidence == 70.0


def test_cell_confidence_is_none_when_no_word_is_measured() -> None:
    cell = LayoutCell(words=(_word("Seller:", 10, 10), _word("Northwind", 60, 10)))
    assert cell.confidence is None


# Values beside and below


def test_label_and_value_on_one_line() -> None:
    words = _row(10, 10, "Seller:", "Northwind", "Ltd")
    values = values_of(words, ["Seller"])
    assert len(values) == 1
    assert values[0].label == "Seller"
    assert values[0].cell.text == "Northwind Ltd"
    assert values[0].below is False


def test_label_alone_takes_the_value_on_the_next_line() -> None:
    words = [*_row(10, 10, "Seller:"), *_row(30, 10, "Northwind")]
    values = values_of(words, ["Seller"])
    assert len(values) == 1
    assert values[0].cell.text == "Northwind"
    assert values[0].below is True


def test_label_alone_takes_the_cell_on_its_right_on_the_same_line() -> None:
    words = [_word("Seller:", 10, 10), _word("Northwind", 200, 10)]
    values = values_of(words, ["Seller"])
    assert [(v.cell.text, v.below) for v in values] == [("Northwind", False)]


def test_two_columns_give_one_value_from_each_side() -> None:
    values = values_of(_page_two_columns(), ["Tax code", "Seller", "Buyer"])
    assert _texts(values) == [
        TAX_CODE_LEFT,
        TAX_CODE_RIGHT,
        "Northwind",
        "Contoso",
    ]
    assert values[0].cell.x0 < 200
    assert values[1].cell.x0 >= 300


def test_label_above_value_in_a_boxed_table() -> None:
    words = [
        *_row(10, 10, "Name"),
        *_row(10, 100, "Tax", "code"),
        *_row(10, 250, "Date"),
        *_row(30, 10, "Alice"),
        *_row(30, 100, TAX_CODE_LEFT),
        *_row(30, 250, "2024"),
    ]
    values = values_of(words, ["Name", "Tax code", "Date"])
    assert [(v.label, v.cell.text, v.below) for v in values] == [
        ("Name", "Alice", True),
        ("Tax code", TAX_CODE_LEFT, True),
        ("Date", "2024", True),
    ]


def test_a_missing_middle_value_gives_only_two_values() -> None:
    words = [
        *_row(10, 10, "Name"),
        *_row(10, 100, "Tax", "code"),
        *_row(10, 250, "Date"),
        *_row(30, 10, "Alice"),
        *_row(30, 250, "2024"),
    ]
    values = values_of(words, ["Name", "Tax code", "Date"])
    assert [(v.label, v.cell.text) for v in values] == [("Name", "Alice"), ("Date", "2024")]


def test_a_cell_below_that_starts_with_a_label_is_no_value() -> None:
    words = [*_row(10, 10, "Seller:"), *_row(30, 10, "Buyer:", "Contoso")]
    values = values_of(words, ["Seller", "Buyer"])
    assert [(v.label, v.cell.text) for v in values] == [("Buyer", "Contoso")]


def test_a_value_beside_that_starts_with_a_label_is_no_value_beside() -> None:
    words = [
        _word("Seller:", 10, 10),
        _word("Buyer:", 200, 10),
        _word("Northwind", 10, 30),
    ]
    values = values_of(words, ["Seller", "Buyer"])
    assert [(v.label, v.cell.text, v.below) for v in values] == [("Seller", "Northwind", True)]


def test_label_without_any_value_gives_no_result() -> None:
    assert values_of(_row(10, 10, "Seller:"), ["Seller"]) == ()


def test_value_too_far_below_is_not_taken() -> None:
    words = [*_row(10, 10, "Seller:"), *_row(60, 10, "Northwind")]
    assert values_of(words, ["Seller"]) == ()


def test_a_cell_below_that_does_not_overlap_is_not_taken() -> None:
    words = [*_row(10, 10, "Seller:"), *_row(30, 300, "Northwind")]
    assert values_of(words, ["Seller"]) == ()


def test_bilingual_label_keeps_its_bracket_out_of_the_value() -> None:
    words = _row(10, 10, "Mã", "số", "thuế", "(Tax", "code):", TAX_CODE_LEFT)
    values = values_of(words, ["Mã số thuế"])
    assert len(values) == 1
    assert values[0].cell.text == TAX_CODE_LEFT


def test_longest_label_wins_where_two_labels_overlap() -> None:
    words = _row(10, 10, "Tax", "code:", TAX_CODE_LEFT)
    values = values_of(words, ["Tax", "Tax code"])
    assert [(v.label, v.cell.text) for v in values] == [("Tax code", TAX_CODE_LEFT)]


def test_label_inside_a_word_is_not_matched() -> None:
    words = _row(10, 10, "Taxation", TAX_CODE_LEFT)
    assert values_of(words, ["Tax"]) == ()


# Input order and skew


def test_shuffled_input_gives_the_same_result() -> None:
    words = _page_two_columns()
    expected = values_of(words, ["Tax code", "Seller", "Buyer"])
    for seed in range(5):
        shuffled = list(words)
        random.Random(seed).shuffle(shuffled)
        assert values_of(shuffled, ["Tax code", "Seller", "Buyer"]) == expected


@pytest.mark.parametrize("degrees", [-2.0, -1.0, 1.0, 2.0])
def test_skewed_page_gives_the_same_values(degrees: float) -> None:
    labels = ["Tax code", "Seller", "Buyer"]
    expected = _texts(values_of(_page_two_columns(), labels))
    turned = _rotate(_page_two_columns(), degrees)
    assert _texts(values_of(turned, labels)) == expected
    assert expected == [TAX_CODE_LEFT, TAX_CODE_RIGHT, "Northwind", "Contoso"]


def test_skewed_page_keeps_each_line_one_line() -> None:
    turned = _rotate(_page_two_columns(), 2.0)
    lines = group_lines(turned)
    assert [len(line.words) for line in lines] == [6, 4]


# Degenerate input and time


def test_no_words_gives_nothing() -> None:
    assert group_lines([]) == ()
    assert values_of([], ["Seller"]) == ()


def test_one_word_gives_one_line_and_no_value() -> None:
    lines = group_lines([_word("Seller:", 10, 10)])
    assert len(lines) == 1
    assert values_of([_word("Seller:", 10, 10)], ["Seller"]) == ()


def test_zero_height_and_empty_words_are_ignored() -> None:
    words = [
        _word("Seller:", 10, 10),
        _word("Flat", 60, 10, height=0.0),
        _word("   ", 80, 10),
        _word("Northwind", 200, 10),
    ]
    values = values_of(words, ["Seller"])
    assert [v.cell.text for v in values] == ["Northwind"]


def test_five_thousand_words_on_one_page_are_fast() -> None:
    words: list[WordBox] = []
    for row in range(500):
        words.extend(_row(row * 20.0, 10, *([TAX_CODE_LEFT] * 10)))
    words.extend(_row(2000.0, 10, "Tax", "code:", TAX_CODE_RIGHT))
    start = time.perf_counter()
    values_of(words, ["Tax code"])
    elapsed = time.perf_counter() - start
    assert len(words) == 5003
    assert elapsed < 3.0


# Fix round 1: several labels in one cell, and values below past another column


def test_labels_in_one_cell_each_take_only_their_own_value() -> None:
    words = _row(10, 10, "Mẫu", "số:", "1", "Ký", "hiệu:", "C26TAA", "Số:", "00000123")
    values = values_of(words, ["Mẫu số", "Ký hiệu", "Số"])
    assert [(v.label, v.cell.text, v.below) for v in values] == [
        ("Mẫu số", "1", False),
        ("Ký hiệu", "C26TAA", False),
        ("Số", "00000123", False),
    ]


def test_each_value_keeps_the_confidence_of_its_own_words() -> None:
    words = [
        WordBox(text="Mẫu", x0=10.0, y0=10.0, x1=28.0, y1=20.0, confidence=95.0),
        WordBox(text="số:", x0=34.0, y0=10.0, x1=52.0, y1=20.0, confidence=95.0),
        WordBox(text="1", x0=58.0, y0=10.0, x1=64.0, y1=20.0, confidence=40.0),
        WordBox(text="Ký", x0=70.0, y0=10.0, x1=82.0, y1=20.0, confidence=90.0),
        WordBox(text="hiệu:", x0=86.0, y0=10.0, x1=116.0, y1=20.0, confidence=90.0),
        WordBox(text="C26TAA", x0=122.0, y0=10.0, x1=158.0, y1=20.0, confidence=92.0),
    ]
    values = values_of(words, ["Mẫu số", "Ký hiệu"])
    assert [(v.cell.text, v.cell.confidence) for v in values] == [
        ("1", 40.0),
        ("C26TAA", 92.0),
    ]


def test_a_label_directly_followed_by_another_label_has_nothing_beside_it() -> None:
    words = _row(10, 10, "Mẫu", "số:", "Ký", "hiệu:", "C26TAA")
    values = values_of(words, ["Mẫu số", "Ký hiệu"])
    assert [(v.label, v.cell.text) for v in values] == [("Ký hiệu", "C26TAA")]


def test_value_below_is_found_past_a_line_of_another_column() -> None:
    words = [
        *_row(10, 10, "Seller:"),
        *_row(17, 300, "Buyer:", "Contoso"),
        *_row(26, 10, "Northwind"),
    ]
    values = values_of(words, ["Seller", "Buyer"])
    assert [(v.label, v.cell.text, v.below) for v in values] == [
        ("Seller", "Northwind", True),
        ("Buyer", "Contoso", False),
    ]


def test_first_overlapping_cell_below_that_is_a_label_gives_no_value() -> None:
    words = [
        *_row(10, 10, "Seller:"),
        *_row(26, 10, "Buyer:", "X"),
        *_row(42, 10, "Northwind"),
    ]
    values = values_of(words, ["Seller", "Buyer"])
    assert [(v.label, v.cell.text) for v in values] == [("Buyer", "X")]
