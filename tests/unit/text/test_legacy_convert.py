"""Tests for the VNI / TCVN3 conversion (M4-T04).

The expectations do not come from the tables under test. Each source row in
``legacy_fixtures.py`` is a copy of the published data: for VNI, the legacy code and the
vnisoft description ("o circumflex grave"); for TCVN3, the legacy code and the NFD letter.
The expected Unicode is built here from those descriptions with ``unicodedata``. All sample
sentences are fictional.
"""

from __future__ import annotations

import unicodedata

import pytest

from docsearch.text.languages.vi.legacy_fonts import (
    LegacyCodec,
    LegacyEncoding,
    convert_if_legacy,
    convert_legacy,
    has_genuine_vietnamese,
)
from docsearch.text.languages.vi.legacy_tables import TCVN3_TO_UNICODE, VNI_TO_UNICODE
from tests.unit.text.legacy_fixtures import TCVN3_ROWS, VNI_ROWS

VNI_COUNT = 132  # VNI letters with a code (Ỵ and ỵ are excluded, the sources disagree)
TCVN3_COUNT = 134
MARKS = {
    "acute": "́",
    "grave": "̀",
    "hook-above": "̉",
    "tilde": "̃",
    "dot-below": "̣",
    "circumflex": "̂",
    "breve": "̆",
    "horn": "̛",
}
# Written out here, not taken from the tables: Vietnamese text as it should read.
HOP_DONG = "Hợp đồng"
VNI_HOP_DONG = "H\xf4\xefp \xf1o\xe0ng"  # ô+ï = ợ, ñ = đ, o+à = ồ
TCVN3_HOP_DONG = "H\xeep \xae\xe5ng"  # ợ, đ, ồ as single TCVN3 codes
SAMPLE_SENTENCES = (
    "công ty trách nhiệm hữu hạn thương mại Đông Hải đã thêm chi nhánh tại Đà Lạt "
    "và bán hàng cho khách hàng mới",
    "ngân hàng thương mại Đông Hải mua lại tài sản cho khách hàng tại Đà Lạt "
    "và Hải Đông, bán lại dịch mới và chi nhánh Đông Hải",
)
PROPER_VIETNAMESE = (
    "Công ty trách nhiệm hữu hạn thương mại Đông Hải đã ký kết hợp đồng cung ứng "
    "dịch vụ cho khách hàng tại Đà Nẵng và Huế, theo quy định của pháp luật hiện hành."
)
ENGLISH = "The quick brown fox jumps over the lazy dog while the committee reviews the report."
FRENCH = "élève à l'école, déjà vu, où naïve façade, déjà vu, où naïve façade. " * 2
TONE_HEAVY_SENTENCE = (
    "Đừng đụng đến đồ đạc, đừng đổ bừa bãi, đứa trẻ đã đủ lớn, ư ừ ù, đừng đùa ở đây ừ."
)


def _compose(description: str) -> str:
    """Expected Unicode letter for a vnisoft description such as 'o horn dot-below'."""
    words = description.split()
    base, rest = words[0], words[1:]
    if rest == ["bar"]:
        return {"D": "Đ", "d": "đ"}[base]
    return unicodedata.normalize("NFC", base + "".join(MARKS[word] for word in rest))


VNI_EXPECTED: dict[str, str] = {code: _compose(desc) for code, desc in VNI_ROWS}
TCVN3_EXPECTED: dict[str, str] = {
    code: unicodedata.normalize("NFC", nfd) for code, nfd in TCVN3_ROWS
}


def _encode(text: str, expected: dict[str, str]) -> str:
    """Legacy text for ``text`` using the independent fixture rows (inverse mapping)."""
    inverse = {letter: code for code, letter in expected.items()}
    return "".join(inverse.get(ch, ch) for ch in unicodedata.normalize("NFC", text))


def test_vni_example_word_is_decoded() -> None:
    assert convert_legacy(VNI_HOP_DONG, LegacyEncoding.VNI) == HOP_DONG


def test_tcvn3_example_word_is_decoded() -> None:
    assert convert_legacy(TCVN3_HOP_DONG, LegacyEncoding.TCVN3) == HOP_DONG


def test_vni_longest_match_takes_the_two_byte_sequence() -> None:
    assert convert_legacy("\xf4\xef", LegacyEncoding.VNI) == "ợ"
    assert convert_legacy("\xf4", LegacyEncoding.VNI) == "ơ"
    assert convert_legacy("o\xe0", LegacyEncoding.VNI) == "ồ"
    assert convert_legacy("o\xe0a", LegacyEncoding.VNI) == "ồa"


def test_tcvn3_longest_match_takes_the_two_byte_sequence() -> None:
    assert convert_legacy("A\xb5", LegacyEncoding.TCVN3) == "À"
    assert convert_legacy("\xb5", LegacyEncoding.TCVN3) == "à"
    assert convert_legacy("\xa2\xca", LegacyEncoding.TCVN3) == "Ấ"


def test_vni_table_has_exactly_the_fixture_letters() -> None:
    assert len(VNI_ROWS) == VNI_COUNT
    assert dict(VNI_TO_UNICODE) == VNI_EXPECTED


def test_every_vni_entry_round_trips() -> None:
    for code, value in VNI_TO_UNICODE.items():
        assert convert_legacy(code, LegacyEncoding.VNI) == value
        assert value == VNI_EXPECTED[code]


def test_tcvn3_table_has_exactly_the_fixture_letters() -> None:
    assert len(TCVN3_ROWS) == TCVN3_COUNT
    assert dict(TCVN3_TO_UNICODE) == TCVN3_EXPECTED


def test_every_tcvn3_entry_round_trips() -> None:
    for code, value in TCVN3_TO_UNICODE.items():
        assert convert_legacy(code, LegacyEncoding.TCVN3) == value
        assert value == TCVN3_EXPECTED[code]


def test_every_fixture_letter_is_converted_from_its_legacy_code() -> None:
    for code, letter in VNI_EXPECTED.items():
        assert convert_legacy(code, LegacyEncoding.VNI) == letter
    for code, letter in TCVN3_EXPECTED.items():
        assert convert_legacy(code, LegacyEncoding.TCVN3) == letter


def test_sentences_round_trip_through_both_encodings() -> None:
    for sentence in SAMPLE_SENTENCES:
        vni = _encode(sentence, VNI_EXPECTED)
        tcvn3 = _encode(sentence, TCVN3_EXPECTED)
        assert convert_legacy(vni, LegacyEncoding.VNI) == unicodedata.normalize("NFC", sentence)
        assert convert_legacy(tcvn3, LegacyEncoding.TCVN3) == unicodedata.normalize("NFC", sentence)


def test_plain_ascii_passes_through_and_digits_stay() -> None:
    text = "Invoice 2024-11, total 1.250,50 (EUR) 100%!"
    assert convert_legacy(text, LegacyEncoding.VNI) == text
    assert convert_legacy(text, LegacyEncoding.TCVN3) == text


def test_mixed_latin_digits_and_punctuation_pass_through_around_legacy_letters() -> None:
    mixed = "Số 12/" + VNI_HOP_DONG + ", mã 3-4."
    assert convert_legacy(mixed, LegacyEncoding.VNI) == "Số 12/" + HOP_DONG + ", mã 3-4."


def test_empty_string() -> None:
    assert convert_legacy("", LegacyEncoding.VNI) == ""
    assert convert_legacy("", LegacyEncoding.TCVN3) == ""
    assert convert_if_legacy("", ["VNI-Times"]) == ("", False)


def test_decoded_text_is_nfc() -> None:
    for encoding, text in (
        (LegacyEncoding.VNI, VNI_HOP_DONG),
        (LegacyEncoding.TCVN3, TCVN3_HOP_DONG),
    ):
        result = convert_legacy(text, encoding)
        assert unicodedata.is_normalized("NFC", result)


def test_font_name_selects_the_encoding_and_converts() -> None:
    assert convert_if_legacy(VNI_HOP_DONG, ["ABCDEF+VNI-Times"]) == (HOP_DONG, True)
    assert convert_if_legacy(TCVN3_HOP_DONG, [".VnTime"]) == (HOP_DONG, True)


def test_normal_font_name_with_short_legacy_text_is_not_converted() -> None:
    assert convert_if_legacy(VNI_HOP_DONG, ["Arial"]) == (VNI_HOP_DONG, False)


def test_text_detection_converts_tone_heavy_legacy_text_without_font() -> None:
    # The text detector needs enough marker letters (tones, đ, ư); plain prose is not enough.
    sentence = TONE_HEAVY_SENTENCE
    legacy = _encode(sentence, VNI_EXPECTED)
    assert convert_if_legacy(legacy) == (unicodedata.normalize("NFC", sentence), True)


def test_ordinary_unicode_vietnamese_is_never_converted() -> None:
    nfd = unicodedata.normalize("NFD", PROPER_VIETNAMESE)
    for text in (PROPER_VIETNAMESE, nfd):
        assert convert_if_legacy(text) == (text, False)
        assert convert_if_legacy(text, ["VNI-Times"]) == (text, False)
        assert convert_if_legacy(text, [".VnTime"]) == (text, False)


def test_ordinary_vietnamese_sentences_stay_unchanged_under_legacy_fonts() -> None:
    for sentence in SAMPLE_SENTENCES:
        assert convert_if_legacy(sentence) == (sentence, False)
        assert convert_if_legacy(sentence, ["VNI-Times"]) == (sentence, False)


def test_english_and_french_are_unchanged() -> None:
    assert convert_if_legacy(ENGLISH) == (ENGLISH, False)
    assert convert_if_legacy(FRENCH) == (FRENCH, False)
    assert convert_if_legacy(FRENCH, ["Arial"]) == (FRENCH, False)


def test_nfd_letter_is_not_decoded_under_a_legacy_font() -> None:
    nfd_o_circumflex = unicodedata.normalize("NFD", "ô")
    assert convert_if_legacy(nfd_o_circumflex, ["VNI-Times"]) == (nfd_o_circumflex, False)


def test_text_that_has_genuine_letters_is_never_decoded() -> None:
    mixed = VNI_HOP_DONG + " ệ"
    assert convert_if_legacy(mixed, ["VNI-Times"]) == (mixed, False)


def test_has_genuine_vietnamese() -> None:
    assert has_genuine_vietnamese(HOP_DONG) is True
    assert has_genuine_vietnamese(VNI_HOP_DONG) is False
    assert has_genuine_vietnamese("") is False


def test_legacy_codec_converts_like_convert_legacy() -> None:
    codec = LegacyCodec(LegacyEncoding.VNI)
    assert codec.encoding == "vni"
    assert codec.convert(VNI_HOP_DONG) == HOP_DONG


@pytest.mark.parametrize(
    "text",
    [
        "Hợp đồng số 12 ngày 01/02/2024",
        "Công ty TNHH Thương Mại Đông Hải",
    ],
)
def test_unicode_titles_do_not_change_on_default_path(text: str) -> None:
    assert convert_if_legacy(text) == (text, False)
