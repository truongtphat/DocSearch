"""Detect Vietnamese text typed in the legacy VNI or TCVN3 (ABC) fonts.

Such text extracts from PDFs as Latin-1 garbage (``Ñoù laø`` instead of ``Đó là``).
It detects that text (this module) and converts it to Unicode (``convert_legacy``, M4-T04).
Pure functions, stdlib only. Never log or print the text that is passed in.
"""

from __future__ import annotations

import enum
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from docsearch.text.languages.vi.legacy_tables import TCVN3_TO_UNICODE, VNI_TO_UNICODE


class LegacyEncoding(enum.StrEnum):
    """Legacy Vietnamese font encodings that the detector can recognise."""

    VNI = "vni"
    TCVN3 = "tcvn3"


# Text with fewer letters than this is never classified (too little signal).
MIN_LETTERS = 40
# Marker score = marker letters / letters. At least this much is needed to classify.
LEGACY_MIN_SCORE = 0.12
# Precomposed (genuine) Vietnamese letters / letters must stay below this ratio.
# Legacy-encoded text has almost none, because its letters are Latin-1 positions.
MAX_GENUINE_RATIO = 0.01

# Characters that dominate VNI output: VNI puts Vietnamese letters on Windows-1252
# positions, so they appear as Latin-1 letters. Letters common in French and English
# (é è à ç ù ï ê â ô û ë) are deliberately not markers, so normal text never scores.
# Detection only: a small hand-picked set. The full conversion tables are in legacy_tables.py.
_VNI_MARKERS = frozenset("ÑñäåýõøöúòóãØÖÚÓÕÝ")

# Characters that dominate TCVN3 (ABC) output: tone marks and extra vowels sit on the
# 0xA0-0xBF symbol block and a few Latin-1 letter positions. Same source as above.
_TCVN3_MARKERS = frozenset("¢¤¨©ª«¬®¸µ¶·¹üþßÿý")  # noqa: RUF001 - U+00B8 is a TCVN3 tone mark, the look-alike is intended

# Symbols U+00A1-U+00BF count as letters: TCVN3 puts tone marks there, inside words.
_SYMBOL_FIRST = 0x00A1
_SYMBOL_LAST = 0x00BF

# Precomposed Vietnamese letters outside the U+1EA0-U+1EF9 block (Ă ă Ơ ơ Ư ư Đ đ).
_GENUINE_LETTERS = frozenset("ĂăƠơƯưĐđ")
_GENUINE_FIRST = 0x1EA0
_GENUINE_LAST = 0x1EF9

_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")
_VNI_NAME_PREFIX = "vni-"
_TCVN3_NAME_PREFIX = ".vn"
# ABC family names that start with "Vn" (VnTime, VnArialH, ...). Only known families
# count, so names such as "Vandana" or "VnPlusSomething" are not flagged.
_TCVN3_FAMILIES = ("time", "arial", "helve", "clarendon", "courier", "book")


def detect_legacy_font_name(font_name: str) -> LegacyEncoding | None:
    """Return the legacy encoding implied by a PDF font name, or None."""
    name = _SUBSET_PREFIX.sub("", font_name).casefold()
    if name.startswith(_VNI_NAME_PREFIX):
        return LegacyEncoding.VNI
    if name.startswith(_TCVN3_NAME_PREFIX) or _is_tcvn3_family(name):
        return LegacyEncoding.TCVN3
    return None


def _is_tcvn3_family(casefolded_name: str) -> bool:
    return any(casefolded_name.startswith("vn" + family) for family in _TCVN3_FAMILIES)


def detect_legacy_text(text: str) -> LegacyEncoding | None:
    """Return the legacy encoding that the letters of ``text`` look like, or None."""
    letters = [ch for ch in text if _is_letter_like(ch)]
    if len(letters) < MIN_LETTERS:
        return None
    if _genuine_ratio(letters) >= MAX_GENUINE_RATIO:
        return None
    vni_score = _marker_score(letters, _VNI_MARKERS)
    tcvn3_score = _marker_score(letters, _TCVN3_MARKERS)
    return _pick_encoding(vni_score, tcvn3_score)


def is_legacy_suspect(text: str, font_names: Iterable[str] = ()) -> bool:
    """True when either a font name or the text itself points to a legacy font."""
    if detect_legacy_text(text) is not None:
        return True
    return any(detect_legacy_font_name(name) is not None for name in font_names)


def _is_letter_like(ch: str) -> bool:
    return ch.isalpha() or _SYMBOL_FIRST <= ord(ch) <= _SYMBOL_LAST


def _is_genuine(ch: str) -> bool:
    return ch in _GENUINE_LETTERS or _GENUINE_FIRST <= ord(ch) <= _GENUINE_LAST


def _is_combining(ch: str) -> bool:
    """Combining diacritical marks (U+0300-U+036F): only Unicode text has them."""
    return "̀" <= ch <= "ͯ"


def _genuine_ratio(letters: list[str]) -> float:
    return sum(1 for ch in letters if _is_genuine(ch)) / len(letters)


def _marker_score(letters: list[str], markers: frozenset[str]) -> float:
    return sum(1 for ch in letters if ch in markers) / len(letters)


def _pick_encoding(vni_score: float, tcvn3_score: float) -> LegacyEncoding | None:
    """Choose the higher score; a tie or two scores below the threshold give None."""
    if max(vni_score, tcvn3_score) < LEGACY_MIN_SCORE or vni_score == tcvn3_score:
        return None
    return LegacyEncoding.VNI if vni_score > tcvn3_score else LegacyEncoding.TCVN3


# Conversion (M4-T04). Keys of the tables are one character per legacy byte.
_TABLES: Mapping[LegacyEncoding, Mapping[str, str]] = {
    LegacyEncoding.VNI: VNI_TO_UNICODE,
    LegacyEncoding.TCVN3: TCVN3_TO_UNICODE,
}
_LONGEST_KEY: Mapping[LegacyEncoding, int] = {
    encoding: max(len(key) for key in table) for encoding, table in _TABLES.items()
}


def convert_legacy(text: str, encoding: LegacyEncoding) -> str:
    """Decode ``text`` written in a legacy encoding to NFC Unicode.

    Longest match wins (VNI tone marks follow their base letter). Characters that no table
    entry covers, such as ASCII letters and digits, pass through unchanged.
    """
    decoded = _decode(text, _TABLES[encoding], _LONGEST_KEY[encoding])
    return unicodedata.normalize("NFC", decoded)


def has_genuine_vietnamese(text: str) -> bool:
    """True when ``text`` is already Unicode Vietnamese: a genuine letter or a combining mark."""
    return any(_is_genuine(ch) or _is_combining(ch) for ch in text)


def convert_if_legacy(text: str, font_names: Iterable[str] = ()) -> tuple[str, bool]:
    """Convert ``text`` when it is legacy-encoded; return ``(text, converted)``.

    The encoding comes from a font name first, else from the letters of the text. Text that
    already contains genuine Vietnamese letters is never converted, and text that is not
    legacy comes back unchanged with ``False``.
    """
    if has_genuine_vietnamese(text):
        return text, False
    encoding = _encoding_from_fonts(font_names)
    if encoding is None:
        encoding = detect_legacy_text(text)
    if encoding is None:
        return text, False
    converted = convert_legacy(text, encoding)
    if converted == text:
        return text, False
    return converted, True


def _encoding_from_fonts(font_names: Iterable[str]) -> LegacyEncoding | None:
    for name in font_names:
        encoding = detect_legacy_font_name(name)
        if encoding is not None:
            return encoding
    return None


def _decode(text: str, table: Mapping[str, str], longest: int) -> str:
    pieces: list[str] = []
    pos = 0
    while pos < len(text):
        size, replacement = _match_at(text, pos, table, longest)
        pieces.append(replacement)
        pos += size
    return "".join(pieces)


def _match_at(text: str, pos: int, table: Mapping[str, str], longest: int) -> tuple[int, str]:
    """Return (characters consumed, replacement) for the longest table key at ``pos``."""
    for size in range(min(longest, len(text) - pos), 0, -1):
        replacement = table.get(text[pos : pos + size])
        if replacement is not None:
            return size, replacement
    return 1, text[pos]


@dataclass(frozen=True)
class LegacyCodec:
    """One legacy encoding as a language-pack converter (the ``LegacyConverter`` protocol)."""

    encoding: LegacyEncoding

    def convert(self, text: str) -> str:
        """Decode ``text`` from this encoding to NFC Unicode."""
        return convert_legacy(text, self.encoding)
