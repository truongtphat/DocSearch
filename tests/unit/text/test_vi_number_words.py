"""Tests of the Vietnamese number-words reader (M13-T04).

Round trips use the test-only speller (``docsearch_testkit.vi_number_speller``); the reader
itself is product code and never imports it.
"""

from __future__ import annotations

import random
import unicodedata

import pytest

from docsearch.text.languages.vi.number_words import parse_vietnamese_number
from docsearch_testkit.vi_number_speller import MAX_VALUE, spell

ROUND_TRIP_COUNT = 2000
ROUND_TRIP_SEED = 20260101

# Every irregular form: mốt, tư, lăm, nhăm, linh, lẻ, ngàn, tỉ, bẩy, plus mười and mươi.
IRREGULAR_FORMS = [
    ("mười", 10),
    ("mười lăm", 15),
    ("mười nhăm", 15),
    ("hai mươi mốt", 21),
    ("hai mươi tư", 24),
    ("hai mươi lăm", 25),
    ("hai mươi nhăm", 25),
    ("một trăm linh năm", 105),
    ("một trăm lẻ năm", 105),
    ("bảy", 7),
    ("bẩy", 7),
    ("năm ngàn", 5000),
    ("một tỉ", 10**9),
    ("một tỷ", 10**9),
]

# The same forms with no accents at all.
UNACCENTED_FORMS = [
    ("muoi lam", 15),
    ("hai muoi mot", 21),
    ("hai muoi tu", 24),
    ("hai muoi nham", 25),
    ("mot tram linh nam", 105),
    ("mot tram le nam", 105),
    ("bay", 7),
    ("bay muoi bay", 77),
    ("nam ngan", 5000),
    ("mot ti", 10**9),
]

TABLE_OF_TWENTY = [
    ("không", 0),
    ("một", 1),
    ("mười một", 11),
    ("hai mươi", 20),
    ("ba mươi chín", 39),
    ("bốn mươi tư", 44),
    ("năm mươi lăm", 55),
    ("sáu mươi mốt", 61),
    ("bảy mươi", 70),
    ("tám mươi tám", 88),
    ("chín mươi chín", 99),
    ("một trăm", 100),
    ("một trăm linh một", 101),
    ("một trăm mười", 110),
    ("hai trăm năm mươi lăm", 255),
    ("chín trăm chín mươi chín", 999),
    ("một nghìn", 1000),
    ("một nghìn không trăm linh bốn", 1004),
    ("mười hai nghìn", 12000),
    ("một triệu hai trăm nghìn", 1_200_000),
    ("một tỷ hai trăm triệu", 1_200_000_000),
    ("chín trăm chín mươi chín nghìn tỷ", 999_000_000_000_000),
]


@pytest.mark.parametrize(("text", "value"), IRREGULAR_FORMS)
def test_irregular_forms_with_accents(text: str, value: int) -> None:
    assert parse_vietnamese_number(text) == value


@pytest.mark.parametrize(("text", "value"), UNACCENTED_FORMS)
def test_irregular_forms_without_accents(text: str, value: int) -> None:
    assert parse_vietnamese_number(text) == value


def test_amount_with_currency_tail() -> None:
    assert parse_vietnamese_number("Một triệu hai trăm nghìn đồng chẵn") == 1_200_000


def test_currency_tail_without_accents() -> None:
    assert parse_vietnamese_number("mot trieu hai tram nghin dong chan") == 1_200_000


def test_country_name_and_vnd_are_ignored() -> None:
    assert parse_vietnamese_number("Một nghìn đồng Việt Nam VNĐ") == 1000


def test_zero_forms() -> None:
    assert parse_vietnamese_number("không") == 0
    assert parse_vietnamese_number("Không đồng chẵn") == 0
    assert parse_vietnamese_number("khong dong chan") == 0


@pytest.mark.parametrize(("text", "value"), TABLE_OF_TWENTY)
def test_table_of_twenty_cases(text: str, value: int) -> None:
    assert parse_vietnamese_number(text) == value


def test_range_edges() -> None:
    assert parse_vietnamese_number(spell(MAX_VALUE)) == MAX_VALUE
    assert parse_vietnamese_number("chín trăm chín mươi chín nghìn tỷ") == 999_000_000_000_000
    assert parse_vietnamese_number("một nghìn tỷ") == 10**12


def test_above_the_range_is_refused() -> None:
    assert parse_vietnamese_number("một triệu tỷ") is None


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", kept).replace("đ", "d")


EDGE_VALUES = [
    0,
    1,
    4,
    5,
    9,
    10,
    11,
    15,
    20,
    21,
    24,
    25,
    40,
    100,
    101,
    105,
    110,
    1000,
    1001,
    1005,
    1010,
    1_000_000,
    1_000_010,
    1_000_021,
    1_000_015,
    10**9,
    10**9 + 1,
    10**9 + 25,
    999_999_999,
    10**11,
    MAX_VALUE,
]


def test_round_trip_edge_values() -> None:
    for value in EDGE_VALUES:
        words = spell(value)
        assert parse_vietnamese_number(words) == value, words
        assert parse_vietnamese_number(_strip_accents(words)) == value, words


def test_round_trip_seeded_random_numbers() -> None:
    rng = random.Random(ROUND_TRIP_SEED)
    for _ in range(ROUND_TRIP_COUNT):
        value = rng.randint(0, MAX_VALUE)
        words = spell(value)
        assert parse_vietnamese_number(words) == value, words
        assert parse_vietnamese_number(_strip_accents(words)) == value, words


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "abc",
        "1200000",
        "1.200.000",
        "đồng chẵn",
        "hai ba",
        "một hai",
        "trăm",
        "triệu",
        "tỷ",
        "linh",
        "một triệu xyz",
        "một tỷ đô la Mỹ",
        "một trăm bốn trăm trăm",
    ],
)
def test_garbage_is_none(text: str) -> None:
    assert parse_vietnamese_number(text) is None
