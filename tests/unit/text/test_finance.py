"""Tests for finance canonical tokens: amounts, dates, codes, driven by pack rules (M2-T04).

All sample text is synthetic. Ambiguous readings are fixed by the pack's `FinanceRules`;
the rows marked "decision" document those choices (see docs/decisions.md, D-024).
"""

from __future__ import annotations

import re
import unicodedata
from types import MappingProxyType

import pytest
from hypothesis import given
from hypothesis import strategies as st

from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages import builtin_registry
from docsearch.text.languages.base import (
    DateOrder,
    FinanceRules,
    LanguagePackError,
    StaticLanguagePack,
    check_finance_rules,
    check_pack,
)

_VI_EN = ("vi", "en")
_EN_VI = ("en", "vi")
_TOKEN_SHAPE = re.compile(r"^(amt\d+(p\d+)?|d\d{8}|[a-z0-9]+)$")


@pytest.fixture(scope="module")
def vi_first() -> FinanceTokenizer:
    return FinanceTokenizer(builtin_registry().enabled(_VI_EN))


@pytest.fixture(scope="module")
def en_first() -> FinanceTokenizer:
    return FinanceTokenizer(builtin_registry().enabled(_EN_VI))


# Amounts: text -> tokens, with the Vietnamese pack first (dot is thousands, comma decimal).
VI_AMOUNTS = [
    ("1500000", ("amt1500000",)),
    ("1.500.000", ("amt1500000",)),
    ("1.500.000 đ", ("amt1500000",)),
    ("1.500.000 đồng", ("amt1500000",)),
    ("2.500.000 VNĐ", ("amt2500000",)),
    ("1.500.000,50", ("amt1500000p5",)),
    ("1.500.000,00", ("amt1500000",)),
    ("tổng cộng 2.500.000 đồng", ("amt2500000",)),
    ("năm 2024", ("amt2024",)),
    ("số 12", ()),  # too short to be an amount without grouping or a currency word
    ("1.500", ("amt1500",)),  # decision: vi thousands dot, so 1.500 is one and a half thousand
    ("1,5", ("amt1p5",)),  # decision: vi comma is the decimal mark
]

# Amounts with the English pack first (comma is thousands, dot decimal).
EN_AMOUNTS = [
    ("1,500,000", ("amt1500000",)),
    ("1,500,000.75", ("amt1500000p75",)),
    ("1500000", ("amt1500000",)),
    ("1.500.000 đ", ("amt1500000",)),  # currency words are shared across enabled packs
    ("1,500", ("amt1500",)),
    ("1.500", ("amt1p5",)),  # decision: en dot is decimal, so 1.500 is 1.5
    ("12.5", ("amt12p5",)),
    ("1,500,000 EUR", ("amt1500000",)),
]

DATE_CASES = [
    ("15/03/2024", ("d20240315",)),
    ("15-03-2024", ("d20240315",)),
    ("15.03.2024", ("d20240315",)),
    ("2024-03-15", ("d20240315",)),
    ("2024/03/15", ("d20240315",)),
    ("ngày 15/03/2024 đã ký", ("d20240315",)),
    ("29/02/2024", ("d20240229",)),
    ("31/02/2024", ()),  # invalid calendar date: no token, and no amount either
    ("15/13/2024", ()),
    ("15/03/24", ()),  # two-digit years are not read
]

CODE_CASES = [
    ("MST: 0123456789-001", ("0123456789001",)),
    ("Mã số thuế 0123456789", ("0123456789",)),
    ("Số hóa đơn: HD-2024/001 A", ("hd2024001",)),
    ("Số hợp đồng 12 345 678", ("12345678",)),
    ("Invoice No: INV 2024-0012", ("inv20240012",)),
    ("Contract number CT-88/2024", ("ct882024",)),
    ("MST 0123456789 Địa chỉ 12 Nguyễn", ("0123456789",)),
]


@pytest.mark.parametrize(("text", "expected"), VI_AMOUNTS)
def test_vi_first_amounts(vi_first: FinanceTokenizer, text: str, expected: tuple[str, ...]) -> None:
    assert vi_first.tokens(text) == expected


@pytest.mark.parametrize(("text", "expected"), EN_AMOUNTS)
def test_en_first_amounts(en_first: FinanceTokenizer, text: str, expected: tuple[str, ...]) -> None:
    assert en_first.tokens(text) == expected


@pytest.mark.parametrize(("text", "expected"), DATE_CASES)
def test_dates_are_canonical(
    vi_first: FinanceTokenizer, text: str, expected: tuple[str, ...]
) -> None:
    assert vi_first.tokens(text) == expected


@pytest.mark.parametrize(("text", "expected"), CODE_CASES)
def test_codes_are_compact(
    vi_first: FinanceTokenizer, text: str, expected: tuple[str, ...]
) -> None:
    assert vi_first.tokens(text) == expected


def test_query_form_matches_index_form(vi_first: FinanceTokenizer) -> None:
    assert vi_first.tokens("1.500.000") == vi_first.tokens("1500000")
    assert vi_first.tokens("15/03/2024") == vi_first.tokens("15-03-2024")


def test_extra_tokens_is_space_separated_and_distinct(vi_first: FinanceTokenizer) -> None:
    text = "1.500.000 đ ngày 15/03/2024, lặp 1.500.000 đ"
    assert vi_first.extra_tokens(text) == "d20240315 amt1500000"


def test_dates_are_not_read_again_as_amounts(vi_first: FinanceTokenizer) -> None:
    assert "amt2024" not in vi_first.tokens("15/03/2024")
    assert vi_first.tokens("2024-03-15") == ("d20240315",)


def test_labelled_code_is_not_read_as_amount(vi_first: FinanceTokenizer) -> None:
    assert vi_first.tokens("MST 0123456789") == ("0123456789",)


def test_empty_and_plain_text_give_no_tokens(vi_first: FinanceTokenizer) -> None:
    assert vi_first.tokens("") == ()
    assert vi_first.tokens("Hợp đồng dịch vụ, không có số liệu.") == ()


@pytest.mark.parametrize(
    ("text", "vi_expected", "en_expected"),
    [
        # decision: `03/04/2024` is valid both ways; the first enabled pack's order wins
        ("03/04/2024", "d20240403", "d20240304"),
        # only one reading is valid, so it is used whatever the pack says
        ("15/03/2024", "d20240315", "d20240315"),
    ],
)
def test_ambiguous_date_follows_first_pack(
    vi_first: FinanceTokenizer,
    en_first: FinanceTokenizer,
    text: str,
    vi_expected: str,
    en_expected: str,
) -> None:
    assert vi_first.tokens(text) == (vi_expected,)
    assert en_first.tokens(text) == (en_expected,)


def test_nfd_input_gives_the_same_tokens_as_nfc(vi_first: FinanceTokenizer) -> None:
    nfd = "1.500.000 đồng ngày 15/03/2024 MST: 0123456789"
    nfc_form = unicodedata.normalize("NFC", nfd)
    decomposed = unicodedata.normalize("NFD", nfd)
    assert vi_first.tokens(decomposed) == vi_first.tokens(nfc_form)
    assert vi_first.tokens(decomposed) == ("d20240315", "0123456789", "amt1500000")


def test_windows_path_with_a_date_gives_the_date(vi_first: FinanceTokenizer) -> None:
    path = r"C:\Documents\Hoa don\15-03-2024\hoa_don_so_12.pdf"
    assert vi_first.tokens(path) == ("d20240315",)


def test_tokenizer_needs_at_least_one_pack() -> None:
    with pytest.raises(LanguagePackError, match="at least one"):
        FinanceTokenizer(())


def test_pack_with_other_separators_is_driven_by_its_own_rules() -> None:
    # A Swiss-style pack: apostrophe thousands, year-first dates, CHF after the amount.
    rules = FinanceRules(
        decimal_sep=".",
        thousands_sep="'",
        date_order=DateOrder.YMD,
        currency_words=("CHF",),
        code_labels=("Ref",),
    )
    pack = StaticLanguagePack(
        code="xx",
        tesseract_code="xxx",
        fold_map=MappingProxyType({}),
        finance=rules,
    )
    tokenizer = FinanceTokenizer([pack])
    assert tokenizer.tokens("1'500'000 CHF") == ("amt1500000",)
    assert tokenizer.tokens("1'500.50") == ("amt1500p5",)
    assert tokenizer.tokens("2024-03-15") == ("d20240315",)
    assert tokenizer.tokens("Ref 88-17") == ("8817",)


@pytest.mark.parametrize(
    "rules",
    [
        FinanceRules(decimal_sep="..", thousands_sep=",", date_order=DateOrder.DMY),
        FinanceRules(decimal_sep=",", thousands_sep=",", date_order=DateOrder.DMY),
        FinanceRules(decimal_sep="#", thousands_sep=",", date_order=DateOrder.DMY),
        FinanceRules(
            decimal_sep=",",
            thousands_sep=".",
            date_order=DateOrder.DMY,
            code_labels=("  ",),
        ),
    ],
)
def test_bad_finance_rules_are_rejected_at_startup(rules: FinanceRules) -> None:
    pack = StaticLanguagePack(
        code="xx", tesseract_code="xxx", fold_map=MappingProxyType({}), finance=rules
    )
    with pytest.raises(LanguagePackError):
        check_pack(pack)


@given(st.text(alphabet="0123456789.,/-: đMSTINVo_HD\n", max_size=120))
def test_tokens_are_well_formed_for_any_input(text: str) -> None:
    tokenizer = FinanceTokenizer(builtin_registry().enabled(_VI_EN))
    tokens = tokenizer.tokens(text)
    assert len(tokens) == len(set(tokens))
    assert all(_TOKEN_SHAPE.match(token) for token in tokens)


def test_number_that_does_not_fit_the_first_pack_is_read_by_the_next(
    en_first: FinanceTokenizer,
) -> None:
    # `1.500.000` is not an English number, so the enabled Vietnamese pack reads it.
    assert en_first.tokens("1.500.000") == ("amt1500000",)
    assert en_first.tokens("1.500,50") == ("amt1500p5",)


def test_mixed_separators_need_the_decimal_mark_on_the_right(vi_first: FinanceTokenizer) -> None:
    # `1,500.5` has its decimal mark on the wrong side for Vietnamese; English reads it.
    assert vi_first.tokens("1,500.5") == ("amt1500p5",)
    assert vi_first.tokens("1,5,5") == ()


def test_pack_separator_outside_the_allowed_set_is_rejected() -> None:
    rules = FinanceRules(decimal_sep=".", thousands_sep=" ", date_order=DateOrder.DMY)
    pack = StaticLanguagePack(
        code="xx", tesseract_code="xxx", fold_map=MappingProxyType({}), finance=rules
    )
    with pytest.raises(LanguagePackError, match="must be"):
        check_pack(pack)


WORD_DATE_CASES = [
    ("ngày 02 tháng 10 năm 2024", ("d20241002",)),
    ("Ngày 2 Tháng 3 Năm 2024", ("d20240302",)),  # words match without regard to case
    ("ký ngày 29 tháng 02 năm 2024.", ("d20240229",)),
    ("ngày 31 tháng 02 năm 2024", ()),  # invalid calendar date: no token and no amount
    ("ngày 15 tháng 13 năm 2024", ()),
]


@pytest.mark.parametrize(("text", "expected"), WORD_DATE_CASES)
def test_dates_written_out_in_vietnamese(
    vi_first: FinanceTokenizer, text: str, expected: tuple[str, ...]
) -> None:
    assert vi_first.tokens(text) == expected


def test_written_out_date_has_the_same_token_as_numeric_form(vi_first: FinanceTokenizer) -> None:
    assert vi_first.tokens("ngày 02 tháng 10 năm 2024") == vi_first.tokens("02/10/2024")


def test_date_words_come_from_the_pack_not_the_code(en_first: FinanceTokenizer) -> None:
    en_only = FinanceTokenizer(builtin_registry().enabled(("en",)))

    assert en_only.tokens("ngày 02 tháng 10 năm 2024") == ("amt2024",)
    assert en_first.tokens("ngày 02 tháng 10 năm 2024") == ("d20241002",)


def test_date_words_must_be_three_words() -> None:
    rules = FinanceRules(
        decimal_sep=",",
        thousands_sep=".",
        date_order=DateOrder.DMY,
        date_words=("ngày", "tháng"),
    )
    with pytest.raises(LanguagePackError):
        check_finance_rules("xx", rules)
    pack = StaticLanguagePack(
        code="xx", tesseract_code="xxx", fold_map=MappingProxyType({}), finance=rules
    )
    with pytest.raises(LanguagePackError):
        FinanceTokenizer([pack])


@pytest.mark.parametrize(
    "text",
    ["HĐ-2023/515", "HĐ2023/515", "HĐ 2023/515", "HD-2023/515", "HD2023/515"],
)
def test_contract_code_label_with_or_without_separator(
    vi_first: FinanceTokenizer, text: str
) -> None:
    assert vi_first.tokens(text) == ("2023515",)


def test_code_label_followed_by_letters_is_not_a_label(vi_first: FinanceTokenizer) -> None:
    # letters glued to the label: no code, and the digits follow a letter so no amount either
    assert vi_first.tokens("HĐX2023") == ()


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("15/03/2024", ("d20240315",)),
        ("1.500.000", ("amt1500000",)),
        ("MST:0109876541", ("0109876541",)),
        ("2024,", ("amt2024",)),
        ("HĐ.01.XY1234567890.05.010124", ()),
        ("ABC.2024", ()),
        ("ABCD-0109876541", ()),
    ],
)
def test_word_tokens_only_when_the_value_is_the_whole_word(
    vi_first: FinanceTokenizer, word: str, expected: tuple[str, ...]
) -> None:
    assert vi_first.word_tokens(word) == expected


def test_word_tokens_do_not_change_index_tokens(vi_first: FinanceTokenizer) -> None:
    assert vi_first.tokens("ABC.2024") == ("amt2024",)
