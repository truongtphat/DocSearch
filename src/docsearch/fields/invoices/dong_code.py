"""The code of the dong as OCR misreads it ("VNB" for "VNĐ") (M15-T30, split of amounts.py).

Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.matching import fold

# The code of the dong as OCR may misread it: a word of two to four letters one letter away.
_DONG_CODE: Final = "vnd"
_KNOWN_CODES: Final = frozenset({"usd", "eur", "gbp", "jpy", "cny", "aud", "sgd", "krw"})
_OCR_DONG_WORD_RE: Final = re.compile(r"(?<=\d)\s+([a-zA-Z]{2,4})\s*$")


def _one_letter_away(word: str, target: str) -> bool:
    """True when ``word`` differs from ``target`` by one letter (a substitution, insertion or
    deletion)."""
    if len(word) == len(target):
        return sum(a != b for a, b in zip(word, target, strict=True)) == 1
    short, long_ = sorted((word, target), key=len)
    if len(long_) - len(short) != 1:
        return False
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


def is_ocr_dong(word: str) -> bool:
    """True when a word is the dong code misread by OCR ("VNB" for "VNĐ"); never a known code."""
    folded = fold(word)
    return folded not in _KNOWN_CODES and _one_letter_away(folded, _DONG_CODE)


def ocr_dong_word(text: str) -> re.Match[str] | None:
    """The match of a last word that OCR misread as the dong code ("10.817.000 VNB")."""
    match = _OCR_DONG_WORD_RE.search(text)
    return match if match is not None and is_ocr_dong(match.group(1)) else None
