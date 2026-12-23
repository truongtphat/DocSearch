"""Currency words of the amount finder (M15-T05): which word counts, before or after a number.

Matching is on the folded text (accents gone, so "đ" is "d"), but the word that counts is decided
on the original text: "đ", "₫" and "đồng" must carry their stroke; accent-free "dong" counts only
after a grouped number ("1.250.000 dong"). Before a number only the codes VND, VNĐ, USD, US$, $,
EUR and € count. A word after the money phrase must not turn it into another phrase: "đồng ý",
"đồng thời", "đồng hồ", "đồng chí", "đồng bào", "đồng chủ" are not money. Pure, no I/O.
"""

from __future__ import annotations

import re
from typing import Final

# Original words (lower case) that count after a number, and the code they stand for.
_SUFFIX_CODES: Final[dict[str, str]] = {
    "đ": "VND",
    "₫": "VND",
    "đồng": "VND",
    "vnd": "VND",
    "vnđ": "VND",
    "usd": "USD",
    "us$": "USD",
    "$": "USD",
    "eur": "EUR",
    "€": "EUR",
}
# Original words that count before a number: no bare "đ" or "đồng".
_PREFIX_CODES: Final[dict[str, str]] = {
    "vnd": "VND",
    "vnđ": "VND",
    "usd": "USD",
    "us$": "USD",
    "$": "USD",
    "eur": "EUR",
    "€": "EUR",
}
_GROUPED_ONLY: Final[dict[str, str]] = {"dong": "VND"}
# Folded words that begin a compound with "đồng" (ordinary words, not money).
_COMPOUND_TAILS: Final[frozenset[str]] = frozenset({"y", "thoi", "ho", "chi", "bao", "chu"})
# Folded forms of the currency words, longest first: a word ending in a letter must not run on.
_FOLDED_WORDS: Final[tuple[str, ...]] = (
    "dong",
    "vnd",
    "usd",
    "us$",
    "eur",
    "$",
    "\u20ac",
    "\u20ab",
    "d",
)


def currency_pattern() -> str:
    """Regex alternation of the folded currency words."""
    parts = []
    for word in _FOLDED_WORDS:
        tail = "(?!\\w)" if word[-1].isalpha() else ""
        parts.append(re.escape(word) + tail)
    return "(?:" + "|".join(parts) + ")"


def currency_code(original: str, *, suffix: bool, grouped: bool) -> str | None:
    """The code of a currency word as written, or None when it does not count here."""
    word = original.lower()
    if not suffix:
        return _PREFIX_CODES.get(word)
    if grouped and word in _GROUPED_ONLY:
        return _GROUPED_ONLY[word]
    return _SUFFIX_CODES.get(word)


_TAIL_WORD_RE: Final = re.compile(r"[\s)]*([a-z]+)")
_VIET_NAM_RE: Final = re.compile(r"[\s)]*viet nam(?!\w)")


def money_tail_ok(folded: str, end: int, *, plain: bool) -> bool:
    """True when the text after a currency word at ``end`` still ends the money phrase.

    A plain number (no separator) followed by a word is not money ("5 đồng hồ"). A compound of
    "đồng" is never money. "chẵn" and "Việt Nam" may follow any amount.
    """
    rest = folded[end : end + 40]
    if _VIET_NAM_RE.match(rest):
        return True
    word = _TAIL_WORD_RE.match(rest)
    if word is None:
        return True
    if word.group(1) == "chan":
        return True
    if word.group(1) in _COMPOUND_TAILS:
        return False
    return not plain


def is_real_number(raw: str) -> bool:
    """True when the number starts with a real ASCII digit, so a lone letter is never one."""
    return raw[:1] in "0123456789" and any(ch in "0123456789" for ch in raw)
