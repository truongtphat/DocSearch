"""Tests for the search normalizer: NFC, accents, đ, offsets, exact mode (M2-T03).

All sample text is synthetic. Hypothesis generates arbitrary text for the length property.
"""

from __future__ import annotations

import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from docsearch.text.languages import builtin_registry
from docsearch.text.normalize import Normalizer, to_nfc

_TONE_MARKS = ("\u0300", "\u0301", "\u0303", "\u0309", "\u0323")  # grave, acute, tilde, hook, dot
_VOWELS = ("a", "ă", "â", "e", "ê", "i", "o", "ô", "ơ", "u", "ư", "y")
_PLAIN_MARKED = ("ă", "â", "ê", "ô", "ơ", "ư", "đ")


@pytest.fixture(scope="module")
def normalizer() -> Normalizer:
    return Normalizer(builtin_registry().enabled(("vi", "en")))


def _vietnamese_accented_letters() -> list[str]:
    """All 134 precomposed Vietnamese letters that carry a diacritic (both cases)."""
    lower = [
        unicodedata.normalize("NFC", vowel + mark) for vowel in _VOWELS for mark in _TONE_MARKS
    ]
    lower.extend(_PLAIN_MARKED)
    upper = [letter.upper() for letter in lower]
    return lower + upper


def _base_letter(letter: str) -> str:
    """Expected search form of one letter: lower case, no accent, đ -> d."""
    decomposed = unicodedata.normalize("NFD", letter.lower())
    base = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", base).replace("đ", "d")


def test_vietnamese_letter_inventory_is_134() -> None:
    letters = _vietnamese_accented_letters()
    assert len(letters) == 134
    assert len(set(letters)) == 134
    assert all(len(letter) == 1 for letter in letters)


@pytest.mark.parametrize("letter", _vietnamese_accented_letters())
def test_every_vietnamese_accented_letter_loses_its_accent(
    normalizer: Normalizer, letter: str
) -> None:
    assert normalizer.normalize_for_search(letter) == _base_letter(letter)


@pytest.mark.parametrize("letter", _vietnamese_accented_letters())
def test_every_vietnamese_letter_keeps_length_one(normalizer: Normalizer, letter: str) -> None:
    assert len(normalizer.normalize_for_search(letter)) == 1


def test_nfc_and_nfd_input_give_the_same_search_form(normalizer: Normalizer) -> None:
    nfc = "Hợp đồng Số 12"
    nfd = unicodedata.normalize("NFD", nfc)
    assert nfc != nfd
    assert normalizer.normalize_for_search(nfc) == normalizer.normalize_for_search(nfd)
    assert normalizer.normalize_for_search(nfd) == "hop dong so 12"


def test_nfd_input_keeps_exact_mode_in_nfc(normalizer: Normalizer) -> None:
    nfd = unicodedata.normalize("NFD", "Hợp đồng")
    assert normalizer.normalize_for_search(nfd, keep_accents=True) == "hợp đồng"


def test_nfd_input_offsets_follow_nfc_text(normalizer: Normalizer) -> None:
    nfd = unicodedata.normalize("NFD", "Đường số 5")
    out = normalizer.normalize_for_search(nfd)
    assert len(out) == len(to_nfc(nfd))
    assert out == "duong so 5"


def test_d_with_stroke_folds_to_d_in_both_cases(normalizer: Normalizer) -> None:
    assert normalizer.normalize_for_search("đ") == "d"
    assert normalizer.normalize_for_search("Đ") == "d"


def test_mixed_english_and_vietnamese(normalizer: Normalizer) -> None:
    dash = chr(0x2013)
    text = f"Invoice No. 42 {dash} Hóa đơn GTGT"
    assert normalizer.normalize_for_search(text) == f"invoice no. 42 {dash} hoa don gtgt"


def test_english_text_passes_through_lower_cased(normalizer: Normalizer) -> None:
    assert normalizer.normalize_for_search("Quarterly Report 2024") == "quarterly report 2024"


def test_accent_stripping_is_limited_to_combining_marks(normalizer: Normalizer) -> None:
    # Hangul syllables decompose into jamo, which are not combining marks: kept as they are.
    hangul = "한"
    assert normalizer.normalize_for_search(hangul) == hangul


def test_capital_dotted_i_keeps_length_and_lower_cases(normalizer: Normalizer) -> None:
    # U+0130 lower-cases to two characters, so it must stay one character.
    out = normalizer.normalize_for_search("İ")
    assert len(out) == 1
    assert out == "i"


def test_keep_accents_mode_keeps_marks_and_lower_cases(normalizer: Normalizer) -> None:
    assert normalizer.normalize_for_search("Hợp Đồng", keep_accents=True) == "hợp đồng"


def test_fold_accents_keeps_case_for_comparison(normalizer: Normalizer) -> None:
    assert normalizer.fold_accents("Hợp Đồng") == "Hop Dong"
    assert normalizer.fold_accents("Ệ") == "E"


def test_windows_path_keeps_separators_and_length(normalizer: Normalizer) -> None:
    path = "D:\\Hồ sơ\\Báo cáo\\Tháng 3.pdf"
    out = normalizer.normalize_for_search(path)
    assert out == "d:\\ho so\\bao cao\\thang 3.pdf"
    assert len(out) == len(path)


def test_query_is_normalised_and_whitespace_collapsed(normalizer: Normalizer) -> None:
    assert normalizer.normalize_query("  Hợp   Đồng \t số  ") == "hop dong so"


def test_exact_query_keeps_accents(normalizer: Normalizer) -> None:
    assert normalizer.normalize_query("  Hợp   Đồng ", exact=True) == "hợp đồng"


def test_empty_text_gives_empty_output(normalizer: Normalizer) -> None:
    assert normalizer.normalize_for_search("") == ""
    assert normalizer.normalize_query("   ") == ""


def test_to_nfc_composes_vietnamese() -> None:
    assert to_nfc(unicodedata.normalize("NFD", "ệ")) == "ệ"


@given(st.text())
def test_output_length_equals_nfc_length(text: str) -> None:
    normalizer = Normalizer(builtin_registry().enabled(("vi", "en")))
    out = normalizer.normalize_for_search(text)
    assert len(out) == len(unicodedata.normalize("NFC", text))


@given(st.text())
def test_exact_output_length_equals_nfc_length(text: str) -> None:
    normalizer = Normalizer(builtin_registry().enabled(("vi", "en")))
    out = normalizer.normalize_for_search(text, keep_accents=True)
    assert len(out) == len(unicodedata.normalize("NFC", text))


@given(st.text())
def test_fold_accents_length_equals_nfc_length(text: str) -> None:
    normalizer = Normalizer(builtin_registry().enabled(("vi", "en")))
    assert len(normalizer.fold_accents(text)) == len(unicodedata.normalize("NFC", text))
