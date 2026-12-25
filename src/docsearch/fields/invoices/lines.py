"""Text rules shared by the invoice readers (M15-T13): company lines, contact lines, numbered
labels, the table heading and per-rate lines. Pure functions of text; no I/O. Never log the text.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.invoices import labels as lab
from docsearch.fields.matching import (
    contains_words,
    fold,
    same_word,
    starts_with_any,
    tokens,
)

# A number that heads a cell: "1.", "1)", "(1)", "I.", "II)", "(a)", "a)".
_ORDINAL_RE: Final = re.compile(
    r"^\s*(?:\(\s*\d{1,2}\s*\)|\d{1,2}\s*[.)]|[IVXLivxl]{1,4}\s*[.)]|\(\s*[a-zA-Z]\s*\)|[a-zA-Z]\s*\))\s*"
)
_DIGITS_ONLY_RE: Final = re.compile(r"[\d\s./()+-]+")
_RATE_WORD: Final = "suất"


def strip_ordinal(text: str) -> str:
    """The cell text without a leading ordinal ("1. Đơn vị bán hàng" gives "Đơn vị bán hàng")."""
    return _ORDINAL_RE.sub("", text, count=1)


def is_company_line(text: str) -> bool:
    """True when the text starts with a company form word or ends with an English one."""
    words = tokens(strip_ordinal(text))
    if not words:
        return False
    if starts_with_any(strip_ordinal(text), lab.COMPANY_START):
        return True
    tail = " ".join(words[-2:])
    return any(tail.endswith(end) for end in lab.COMPANY_END)


def is_contact_line(text: str) -> bool:
    """True for an address, a phone, a web or an account line, or a line of figures only."""
    folded = fold(text)
    if _DIGITS_ONLY_RE.fullmatch(text.strip()) is not None:
        return True
    return any(contains_words(folded, word) for word in lab.CONTACT_WORDS)


def is_table_heading(text: str) -> bool:
    """True for the item table's heading: "Thành tiền", or at least two column names."""
    folded = fold(text)
    if contains_words(folded, "thanh tien"):
        return True
    hits = sum(1 for column in lab.TABLE_COLUMNS if contains_words(folded, fold(column)))
    return hits >= 2


def is_rate_text(text: str) -> bool:
    """True when the text names a rate: a "%" or the word "suất" (rate)."""
    return "%" in text or contains_words(fold(text), _RATE_WORD)


_TITLE_KINDS: Final[tuple[tuple[str, ...], ...]] = tuple(
    tuple(tokens(kind)) for kind in (lab.TITLE_KIND, lab.TITLE_KIND_EN, lab.TITLE_KIND_ONLY)
)
_TAIL_TOKENS: Final[tuple[str, ...]] = tuple(
    token for word in lab.TITLE_TAIL for token in tokens(word)
)
_JUNK: Final = " .:-*"


def is_title_word(word: str) -> bool:
    """True when the word may follow the title kind ("giá", "trị", "gia tăng", "bán hàng")."""
    return any(same_word(known, word) for known in _TAIL_TOKENS)


def is_title_text(text: str) -> bool:
    """True when the text is a title kind followed only by title words ("HÓA ĐƠN GIÁ TRỊ GTGT")."""
    words = tokens(strip_ordinal(text))
    for kind in _TITLE_KINDS:
        if tuple(words[: len(kind)]) == kind:
            return all(is_title_word(word) for word in words[len(kind) :])
    return False


def _has_words(words: list[str], phrase: str) -> bool:
    """True when the phrase's words stand together in the list, exactly (no OCR tolerance: a short
    paper word such as "phiếu" must not match "hiệu" in "Ký hiệu")."""
    part = tokens(phrase)
    return any(words[i : i + len(part)] == part for i in range(len(words) - len(part) + 1))


def names_paper(text: str) -> bool:
    """True when the text names another paper (a minutes, a list, a request, a quotation …)."""
    words = tokens(text)
    return any(_has_words(words, word) for word in lab.PAPER_TITLES)


def starts_with_paper(text: str) -> bool:
    """True when the text begins with another paper's title word (after a number or junk)."""
    words = tokens(strip_ordinal(text).lstrip(_JUNK))
    return any(words[: len(tokens(word))] == tokens(word) for word in lab.PAPER_TITLES)


def names_any(text: str, phrases: tuple[str, ...]) -> bool:
    """True when one of the phrases stands in the text as whole words (see ``_has_words``)."""
    words = tokens(text)
    return any(_has_words(words, phrase) for phrase in phrases)


def names_other_paper(text: str) -> bool:
    """True when the text names another paper or event: a contract, an order, a replaced invoice."""
    return names_any(text, lab.OTHER_PAPER_WORDS)


NAME_EDGE: Final = " ,;:."
"""Characters stripped from the edges of a name or a wording (stops and separators)."""


_WEB_OR_MAIL_RE: Final = re.compile(r"@|www\.|\.(?:vn|com|net|org)\b", re.IGNORECASE)
_SPACED_LETTERS_RE: Final = re.compile(r"\S(?: \S)+")


def unspaced(text: str) -> str:
    """The text with letters spaced out ("H Ó A  Đ Ơ N" gives "HÓA  ĐƠN"): only runs of single
    characters joined by single spaces change, so a double space still ends a word."""
    return _SPACED_LETTERS_RE.sub(lambda match: match.group(0).replace(" ", ""), text)


def is_title_prefix(text: str) -> bool:
    """True when the words before a title are no other paper's: a part such as "VAT", "E-",
    "LIÊN 1" or a page mark (digits are allowed)."""
    return all(word in lab.TITLE_PREFIX_WORDS for word in tokens(text) if not word.isdigit())


def is_capitals(text: str) -> bool:
    """True when every letter of the text is a capital (a title, not a sentence)."""
    letters = [char for char in text if char.isalpha()]
    return bool(letters) and all(char.isupper() for char in letters)


def is_address_line(text: str) -> bool:
    """True for an address: it starts with an address word or a number, or names a province."""
    words = tokens(strip_ordinal(text))
    if not words:
        return False
    if words[0] in lab.ADDRESS_START_WORDS or words[0].isdigit():
        return True
    return any(contains_words(fold(text), word) for word in lab.PROVINCE_WORDS)


def is_name_break(text: str) -> bool:
    """True for a line that can never continue a name: an address, a contact or bank line, a
    web or mail address, a bracketed note, or a company name of its own."""
    stripped = text.strip()
    if stripped.startswith("(") or stripped.split()[:1] == ["STT"]:  # "STT": the table's first head
        return True
    if _WEB_OR_MAIL_RE.search(text) is not None:
        return True
    return is_address_line(text) or is_contact_line(text) or is_company_line(text)
