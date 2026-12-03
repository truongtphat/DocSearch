"""Tests for legacy VNI / TCVN3 detection (M1-T06).

The synthetic samples use a HAND-MADE SUBSET of the legacy encodings: 17 Vietnamese
letters, each mapped to one Windows-1252 byte, once in a VNI-like layout and once in a
TCVN3-like layout. They are NOT the official VNI or TCVN3 tables; the full tables come
with M4-T04. All sample sentences are fictional.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

from docsearch.text.languages.vi.legacy_fonts import (
    _TCVN3_MARKERS,
    _VNI_MARKERS,
    LegacyEncoding,
    detect_legacy_font_name,
    detect_legacy_text,
    is_legacy_suspect,
)
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import iter_truth

# Hand-made VNI-like positions (Windows-1252 byte values) for Vietnamese letters.
_VNI_BYTES: dict[str, int] = {
    "Đ": 0xD1,
    "đ": 0xF1,
    "ă": 0xE4,
    "â": 0xE5,
    "ê": 0xFD,
    "ô": 0xF5,
    "ơ": 0xF8,
    "ư": 0xF6,
    "á": 0xFA,
    "à": 0xF2,
    "ả": 0xF3,
    "ã": 0xE3,
    "ạ": 0xD8,
    "ệ": 0xD6,
    "ữ": 0xDA,
    "ị": 0xD3,
    "ộ": 0xD5,
    "ớ": 0xDD,
}

# Hand-made TCVN3-like positions (Windows-1252 byte values) for the same letters.
_TCVN3_BYTES: dict[str, int] = {
    "Đ": 0xA2,
    "đ": 0xA4,
    "ă": 0xA8,
    "â": 0xA9,
    "ê": 0xAA,
    "ô": 0xAB,
    "ơ": 0xAC,
    "ư": 0xAE,
    "á": 0xB8,
    "à": 0xB5,
    "ả": 0xB6,
    "ã": 0xB7,
    "ạ": 0xB9,
    "ệ": 0xFC,
    "ữ": 0xFE,
    "ị": 0xDF,
    "ộ": 0xFF,
    "ớ": 0xFD,
}

# Fictional sentences, each with 80 or more letters once encoded.
SAMPLE_SENTENCES: tuple[str, ...] = (
    "công ty trách nhiệm hữu hạn thương mại Đông Hải đã thêm chi nhánh tại Đà Lạt "
    "và bán hàng cho khách hàng mới",
    "ngân hàng thương mại Đông Hải mua lại tài sản cho khách hàng tại Đà Lạt "
    "và Hải Đông, bán lại dịch mới và chi nhánh Đông Hải",
    "công ty bán hàng cho khách tại chi nhánh Đông Hải, đã thêm dịch mới "
    "và mua lại tài sản cho ngân hàng Đà Lạt",
)

PROPER_VIETNAMESE = (
    "Công ty trách nhiệm hữu hạn thương mại Đông Hải đã ký kết hợp đồng cung ứng "
    "dịch vụ cho khách hàng tại Đà Nẵng và Huế, theo quy định của pháp luật hiện hành."
)
FRENCH = "élève à l'école, déjà vu, où naïve façade. " * 4
ENGLISH = (
    "The quick brown fox jumps over the lazy dog while the committee reviews the annual report. "
) * 2


def _encode_legacy(text: str, table: dict[str, int]) -> str:
    """Map each table letter to its legacy glyph; other characters pass through."""
    return "".join(bytes([table[ch]]).decode("cp1252") if ch in table else ch for ch in text)


def _vni(text: str) -> str:
    return _encode_legacy(text, _VNI_BYTES)


def _tcvn3(text: str) -> str:
    return _encode_legacy(text, _TCVN3_BYTES)


def test_font_names_vni() -> None:
    for name in ("VNI-Times", "VNI-Helve", "VNI-Aptima", "vni-times"):
        assert detect_legacy_font_name(name) is LegacyEncoding.VNI


def test_font_names_tcvn3() -> None:
    for name in (".VnTime", ".VnArial", ".VnClarendon", "VnTimeH", "VnArialH"):
        assert detect_legacy_font_name(name) is LegacyEncoding.TCVN3


def test_font_name_subset_prefix() -> None:
    assert detect_legacy_font_name("ABCDEF+VNI-Times") is LegacyEncoding.VNI
    assert detect_legacy_font_name("AAAAAA+.VnTime") is LegacyEncoding.TCVN3
    assert detect_legacy_font_name("ABCDEF+Arial") is None


def test_normal_fonts_not_flagged() -> None:
    for name in ("Arial", "TimesNewRomanPSMT", "Calibri", "Verdana", "VnPlusSomething", "Vandana"):
        assert detect_legacy_font_name(name) is None, name


def test_vni_sample_detected() -> None:
    for sentence in SAMPLE_SENTENCES:
        assert detect_legacy_text(_vni(sentence)) is LegacyEncoding.VNI, sentence
    combined = " ".join(_vni(sentence) for sentence in SAMPLE_SENTENCES)
    assert detect_legacy_text(combined) is LegacyEncoding.VNI


def test_tcvn3_sample_detected() -> None:
    for sentence in SAMPLE_SENTENCES:
        assert detect_legacy_text(_tcvn3(sentence)) is LegacyEncoding.TCVN3, sentence
    combined = " ".join(_tcvn3(sentence) for sentence in SAMPLE_SENTENCES)
    assert detect_legacy_text(combined) is LegacyEncoding.TCVN3


def test_samples_have_at_least_80_letters() -> None:
    for sentence in SAMPLE_SENTENCES:
        assert sum(1 for ch in sentence if ch.isalpha()) >= 80


def test_proper_vietnamese_not_flagged() -> None:
    nfc = unicodedata.normalize("NFC", PROPER_VIETNAMESE)
    nfd = unicodedata.normalize("NFD", PROPER_VIETNAMESE)
    assert detect_legacy_text(nfc) is None
    assert detect_legacy_text(nfd) is None


def test_english_and_french_not_flagged() -> None:
    assert detect_legacy_text(FRENCH) is None
    assert detect_legacy_text(ENGLISH) is None


def test_short_text_returns_none() -> None:
    short = _vni("công ty trách nhiệm")
    assert detect_legacy_text(short) is None
    assert detect_legacy_text(_vni(SAMPLE_SENTENCES[0])) is LegacyEncoding.VNI


def test_set_a_has_no_false_positives(tmp_path: Path) -> None:
    generate_set_a(tmp_path, count=20, seed=3)
    units = [unit.text for _doc, truth in iter_truth(tmp_path) for unit in truth.units]
    assert units
    flagged = [index for index, text in enumerate(units) if detect_legacy_text(text) is not None]
    assert flagged == []


def test_is_legacy_suspect_combines_name_or_text() -> None:
    assert is_legacy_suspect(_vni(SAMPLE_SENTENCES[0])) is True
    assert is_legacy_suspect(PROPER_VIETNAMESE, ["VNI-Times"]) is True
    assert is_legacy_suspect(PROPER_VIETNAMESE, ["Arial"]) is False
    assert is_legacy_suspect(ENGLISH) is False


def test_marker_constants_have_no_ascii_letters() -> None:
    for markers in (_VNI_MARKERS, _TCVN3_MARKERS):
        assert [ch for ch in markers if ch.isascii() and ch.isalpha()] == []
