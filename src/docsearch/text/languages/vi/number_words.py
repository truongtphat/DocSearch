"""Read Vietnamese number words back to an integer (M13-T04). Pure functions, no I/O.

``parse_vietnamese_number("Một triệu hai trăm nghìn đồng chẵn") == 1200000``. Accents are
optional: the text is folded first (lower case, marks removed, đ -> d), so "mot trieu hai
tram nghin" reads the same. Once folded, "mười" and "mươi" are one word: after a digit it
multiplies by ten ("hai mươi" is 20), elsewhere it adds ten ("mười" is 10). Filler and
currency words ("đồng", "chẵn", "việt nam", "vnđ") are ignored. Never log the text passed in.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

MAX_READABLE: Final = 999_999_999_999_999
_DIGITS: Final[dict[str, int]] = {
    "khong": 0,
    "mot": 1,
    "hai": 2,
    "ba": 3,
    "bon": 4,
    "tu": 4,
    "nam": 5,
    "lam": 5,
    "nham": 5,
    "sau": 6,
    "bay": 7,
    "tam": 8,
    "chin": 9,
}
_TEN: Final = "muoi"
_HUNDRED: Final = "tram"
_FILLERS: Final = frozenset({"linh", "le", "dong", "chan", "vnd"})
_TYE: Final = 10**9
_SCALES: Final[dict[str, int]] = {
    "nghin": 10**3,
    "ngan": 10**3,
    "trieu": 10**6,
    "ty": _TYE,
    "ti": _TYE,
}
_VIET_NAM_RE: Final = re.compile(r"\bviet nam\b")
_SEPARATORS_RE: Final = re.compile(r"[./,;:()\-]")
_D_WITH_STROKE: Final = "đ"


class _UnreadableError(Exception):
    """Internal signal: the words do not spell a number. Never leaves this module."""


def fold_text(text: str) -> str:
    """Lower case, NFC, combining marks removed and đ -> d: the form the words are matched in."""
    decomposed = unicodedata.normalize("NFD", unicodedata.normalize("NFC", text).lower())
    kept = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", kept).replace(_D_WITH_STROKE, "d")


@dataclass(slots=True)
class _Reader:
    """The state of one reading.

    ``total`` holds the closed scale groups (nghìn, triệu, tỷ); ``block`` the value below one
    thousand already closed by trăm or mười; ``digit`` the last digit word, not yet multiplied.
    """

    total: int = 0
    block: int = 0
    digit: int | None = None
    seen: bool = False

    def feed(self, token: str) -> None:
        if token in _FILLERS:
            return
        if token in _DIGITS:
            self.seen = True
            self._set_digit(_DIGITS[token])
        elif token == _TEN:
            self.seen = True
            self._ten()
        elif token == _HUNDRED:
            self.seen = True
            self._hundred()
        elif token in _SCALES:
            self.seen = True
            self._scale(_SCALES[token])
        else:
            raise _UnreadableError

    def _set_digit(self, value: int) -> None:
        if self.digit is not None:
            raise _UnreadableError
        self.digit = value

    def _ten(self) -> None:
        if self.digit is None:
            self.block += 10
        else:
            self.block += self.digit * 10
            self.digit = None

    def _hundred(self) -> None:
        if self.digit is None:
            raise _UnreadableError
        self.block += self.digit * 100
        self.digit = None

    def _scale(self, multiplier: int) -> None:
        if self.digit is None and self.block == 0 and self.total == 0:
            raise _UnreadableError
        value = self.block + (self.digit or 0)
        if multiplier == _TYE:
            self.total = (self.total + value) * multiplier
        else:
            self.total += value * multiplier
        self.block = 0
        self.digit = None

    def result(self) -> int:
        value = self.total + self.block + (self.digit or 0)
        if value > MAX_READABLE:
            raise _UnreadableError
        return value


def _tokens(text: str) -> list[str]:
    folded = _VIET_NAM_RE.sub(" ", fold_text(text))
    return _SEPARATORS_RE.sub(" ", folded).split()


def parse_vietnamese_number(text: str) -> int | None:
    """'Một triệu hai trăm nghìn đồng chẵn' → 1200000. None when the text holds no number
    or has a word that is not a number word (after stripping the currency tail).

    Readable range: 0 to 999 999 999 999 999.
    """
    reader = _Reader()
    try:
        for token in _tokens(text):
            reader.feed(token)
        if not reader.seen:
            return None
        return reader.result()
    except _UnreadableError:
        return None
