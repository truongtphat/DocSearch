"""Title block, folding and word matching of the field readers (M15-T04)."""

from __future__ import annotations

import pytest

from docsearch.fields.base import PageText
from docsearch.fields.matching import contains_words, fold
from docsearch.fields.titles import Group, find_title, title_block
from docsearch.text.normalize import to_nfc

NATIONAL_HEADER = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\nĐộc lập - Tự do - Hạnh phúc\n"


def _page(text: str) -> PageText:
    return PageText(number=1, text=text)


def test_national_header_and_rules_are_skipped() -> None:
    text = NATIONAL_HEADER + "-----------\nHỢP ĐỒNG MUA BÁN\nSố: 12/2026/HĐMB\nBÊN A:\n"
    assert title_block(_page(text)) == ("hop dong mua ban",)


def test_a_title_over_two_lines_is_one_block() -> None:
    text = "HỢP ĐỒNG CUNG CẤP\nDỊCH VỤ VẬN CHUYỂN\nHôm nay, ngày 05 tháng 3 năm 2026, hai bên gồm:"
    assert title_block(_page(text)) == ("hop dong cung cap", "dich vu van chuyen")


def test_block_stops_at_an_ordinary_sentence_and_at_a_party_line() -> None:
    text = "HỢP ĐỒNG THUÊ\nĐây là câu thường của văn bản.\nTIÊU ĐỀ SAU"
    assert title_block(_page(text)) == ("hop dong thue",)
    party = "HỢP ĐỒNG THUÊ\nBÊN CHO THUÊ:\nCÔNG TY VÍ DỤ"
    assert title_block(_page(party)) == ("hop dong thue",)


def test_letterhead_and_contact_lines_do_not_stop_the_title() -> None:
    text = "CÔNG TY TNHH VÍ DỤ\nĐịa chỉ: Đường Ví Dụ 1\n----------\nHỢP ĐỒNG MUA BÁN"
    assert title_block(_page(text)) == ("hop dong mua ban",)


def test_only_the_first_forty_lines_are_searched() -> None:
    lines = ["----------"] * 40 + ["HỢP ĐỒNG"]
    assert title_block(_page("\n".join(lines))) == ()
    assert title_block(_page("\n".join(["----------"] * 39 + ["HỢP ĐỒNG"]))) == ("hop dong",)


def test_fold_removes_accents_and_keeps_the_length() -> None:
    sample = "HỢP ĐỒNG Đ đ ệ ư ê ấ e\u0302"
    assert fold(sample) == "hop dong d d e u e a e"
    assert len(fold(sample)) == len(to_nfc(sample))


@pytest.mark.parametrize(
    ("line", "phrase"),
    [
        ("HỢP ĐỒNG MUA BÁN", "hop dong"),
        ("hop dog mua ban", "hop dong"),  # one wrong character in a long word
        ("hop dongg mua ban", "hop dong"),  # one extra character
        ("hop dog", "hop dong"),  # one missing character
        ("h0p d0ng", "hop dong"),  # OCR confusion in a short word, one error in a long one
        ("5o hop", "so hop"),  # OCR confusion 5 for s in a short word
        ("Số hợp đồng", "so hop dong"),
    ],
)
def test_contains_words_accepts_one_error_in_a_long_word(line: str, phrase: str) -> None:
    assert contains_words(line, phrase)


@pytest.mark.parametrize(
    ("line", "phrase"),
    [
        ("hop dgg mua ban", "hop dong"),  # two errors in the long word "dong"
        ("hop xyz mua ban", "hop dong"),  # the second word is not close enough
        ("sa hop", "so hop"),  # a short word must be exact apart from the confusions
        ("hop mua dong", "hop dong"),  # words are adjacent in order only
        ("dong hop", "hop dong"),  # order matters
        ("", "hop dong"),
    ],
)
def test_contains_words_refuses_near_misses_it_must_refuse(line: str, phrase: str) -> None:
    assert not contains_words(line, phrase)


@pytest.mark.parametrize(
    ("line", "group"),
    [
        ("BAO LANH THUC HIEN HOP DONG", Group.OTHER),
        ("THƯ BẢO LÃNH", Group.OTHER),
        ("CHỨNG THƯ BẢO LÃNH", Group.OTHER),
        ("HỢP ĐỒNG BẢO LÃNH", Group.CONTRACT),
    ],
)
def test_guarantee_letter_titles_are_no_contract_title(line: str, group: Group) -> None:
    head = find_title(_page(line))
    assert head is not None
    assert head.group is group
