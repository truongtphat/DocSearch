"""Repairs of values read from a scan (M15-T40): contract numbers, fixed phrases, OCR letters.

The functions are pure; the readers are tested in ``test_heading`` and ``test_parties``. Every
name and number here is invented.
"""

from __future__ import annotations

import unicodedata

import pytest

from docsearch.fields.contracts.scan_repair import (
    joined_number,
    number_key,
    repair_phrases,
    repaired_number,
)


@pytest.mark.parametrize(
    ("raw", "joined"),
    [
        ("HD.01.AB2500/BVDM-01 01234567", "HD.01.AB2500/BVDM-0101234567"),
        ("HD.01.AB2500/B VDM-01 01234567", "HD.01.AB2500/BVDM-0101234567"),
    ],
)
def test_one_to_three_pieces_of_capitals_and_digits_are_joined(raw: str, joined: str) -> None:
    assert joined_number(raw) == joined


@pytest.mark.parametrize(
    "raw",
    [
        "12/3A Nguyễn Trãi",  # a word in lower case after the number
        "01/HĐMB 2026",  # a year alone
        "01/HĐMB 05/03/2026",  # a date alone
        "01/HĐMB",  # nothing after the number
        "01/A 1 2 3 4",  # more than three pieces
        "01/HĐMB-2026 TRANG 1",  # a word in capitals
        "123/HĐ CÔNG TY",
        "01/HĐMB 12.2026",  # a month alone
        "01/HĐMB 05 03 2026",  # a date split at its marks
        "01/HĐMB 05/03 2026",
    ],
)
def test_no_join_with_words_a_year_a_date_or_too_many_pieces(raw: str) -> None:
    assert joined_number(raw) is None


def test_repaired_number_reads_hd_before_a_dot_or_a_dash_as_hd_with_the_accent() -> None:
    assert repaired_number("HD.01.AB25/XYZ-1") == "HĐ.01.AB25/XYZ-1"
    assert repaired_number("HD-01/AB") == "HĐ-01/AB"
    assert repaired_number("HDMB-01") == "HĐMB-01"


def test_repaired_number_joins_then_reads_hd() -> None:
    assert repaired_number("HD.01.AB2500/B VDM-01 01234567") == "HĐ.01.AB2500/BVDM-0101234567"


def test_repaired_number_leaves_a_number_without_hd_as_it_is() -> None:
    assert repaired_number("01/HĐMB") == "01/HĐMB"


def test_number_key_maps_one_i_l_and_zero_o_and_drops_spaces() -> None:
    assert number_key("11 / 2O26/HĐMB-SM") == number_key("1I/2026/HDMB-SM")
    assert number_key("15/2026/HĐMB-SM") != number_key("16/2026/HĐMB-SM")


@pytest.mark.parametrize(
    ("value", "repaired"),
    [
        ("HOP DONG MUA BAN", "HỢP ĐỒNG MUA BÁN"),
        ("PHU LUC HỢP DONG", "PHỤ LỤC HỢP ĐỒNG"),
        ("CÔNG TY CO PHAN DƯỢC PHAM MẪU", "CÔNG TY CỔ PHẦN DƯỢC PHẨM MẪU"),
        ("CÔNG TY CỎ PHÀN DƯỢC PHẢM MẪU", "CÔNG TY CỔ PHẦN DƯỢC PHẨM MẪU"),
        ("BỆNH VIEN DA KHOA VI DU", "BỆNH VIỆN ĐA KHOA VI DU"),
        ("Công ty co phan Demo", "Công ty cổ phần Demo"),
        ("HOP DONG MUA BAN HANG HOA", "HỢP ĐỒNG MUA BÁN HÀNG HÓA"),
    ],
)
def test_fixed_phrases_get_their_accents_in_the_case_of_the_scan(value: str, repaired: str) -> None:
    assert repair_phrases(value) == repaired


@pytest.mark.parametrize("value", ["NGUYEN VAN AN", "MAU", "VI DU", "HỢP ĐỒNG KINH TẾ"])
def test_a_single_word_or_a_proper_name_is_kept_as_read(value: str) -> None:
    assert repair_phrases(value) == value


def test_a_value_in_decomposed_letters_is_repaired_like_a_composed_one() -> None:
    decomposed = unicodedata.normalize("NFD", "CÔNG TY CỎ PHÀN MẪU")
    assert repair_phrases(decomposed) == "CÔNG TY CỔ PHẦN MẪU"
