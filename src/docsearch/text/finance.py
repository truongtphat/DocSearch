"""Finance canonical tokens: amounts, dates and codes (M2-T04, architecture §8, D-024).

The engine is generic. Separators, date order, currency words and code labels all come from
the enabled language packs (`FinanceRules`); no locale is written in this module. Tokens go
into `extra_tokens` at index time and are built the same way from the query at search time.

Canonical forms: amount `1.500.000 đ` -> `amt1500000`; date `15/03/2024` -> `d20240315`;
code `MST: 0123456789-001` -> `0123456789001` (compact: lower-case letters and digits only).
Dates and codes are masked before amounts are read, so `2024` in a date is not an amount.
Pure functions, no I/O. Never log the text that is passed in.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from datetime import date

from docsearch.text.languages.base import DateOrder, FinanceRules, LanguagePack, LanguagePackError
from docsearch.text.normalize import to_nfc

# Plain digit runs shorter than this are not amounts unless a currency word follows.
MIN_PLAIN_AMOUNT_DIGITS = 4

# Day/month/year with one separator kind (`.`, `/` or `-`), and year-first (ISO-like) dates.
_DMY_OR_MDY = re.compile(r"(?<!\w)(\d{1,2})([./-])(\d{1,2})\2(\d{4})(?!\w)")
_YMD = re.compile(r"(?<!\w)(\d{4})([./-])(\d{1,2})\2(\d{1,2})(?!\w)")
# A code starts with a digit (letters may come first) and continues with digit groups.
_CODE_BODY = r"(?:[A-Za-z]{1,6}[ /-]*)?\d[A-Za-z0-9]*(?:[ /-]+\d[A-Za-z0-9]*)*"
_LABEL_TAIL = r"[ \t:#.-]*"


def _words_alternation(words: Iterable[str]) -> str:
    """Alternation of escaped words, longest first so that `VNĐ` wins over `đ`."""
    ordered = sorted(set(words), key=len, reverse=True)
    return "|".join(re.escape(word) for word in ordered)


def _separator_class(chars: Iterable[str]) -> str:
    """Regex character class for the separator characters of the enabled packs."""
    return "[" + "".join(re.escape(ch) for ch in sorted(set(chars))) + "]"


def _amount_pattern(currency_words: Sequence[str], chars: Iterable[str]) -> re.Pattern[str]:
    sep = _separator_class(chars)
    number = rf"\d{{1,3}}(?:{sep}\d{{3}})+(?:{sep}\d+)?|\d+(?:{sep}\d+)?"
    not_inside = rf"(?<!\w)(?<!\d{sep})"
    tail = ""
    if currency_words:
        tail = r"(?:\s*(?P<cur>" + _words_alternation(currency_words) + r")(?!\w))?"
    return re.compile(
        not_inside + r"(?P<num>" + number + r")(?![\w]|" + sep + r"\d)" + tail,
        re.IGNORECASE,
    )


def _code_pattern(code_labels: Sequence[str]) -> re.Pattern[str] | None:
    if not code_labels:
        return None
    return re.compile(
        r"(?<!\w)(?:"
        + _words_alternation(code_labels)
        + r")(?![A-Za-z])"
        + _LABEL_TAIL
        + r"(?P<code>"
        + _CODE_BODY
        + r")(?![A-Za-z0-9])",
        re.IGNORECASE,
    )


def _word_date_pattern(triples: Sequence[Sequence[str]]) -> re.Pattern[str] | None:
    """Day, month and year written out ("ngày 02 tháng 10 năm 2024"), one union of all packs.

    Each word stands before its number. Words match without regard to case; the digits are
    checked as a calendar date by the caller.
    """
    if not triples:
        return None
    day, month, year = (_words_alternation(item[i] for item in triples) for i in range(3))
    return re.compile(
        rf"(?<!\w)(?:{day})\s*(?P<d>\d{{1,2}})\s*(?:{month})\s*(?P<m>\d{{1,2}})"
        rf"\s*(?:{year})\s*(?P<y>\d{{4}})(?!\w)",
        re.IGNORECASE,
    )


def _valid_groups(groups: Sequence[str]) -> bool:
    """Thousands groups: the first has 1 to 3 digits, each later one exactly 3."""
    return 1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])


def _split_number(number: str, rules: FinanceRules) -> tuple[str, str] | None:
    """Integer and fraction digits of a number, read with one pack's separators.

    None when the number does not fit the pack. A repeated separator must be the thousands
    separator. With both separators the rightmost must be the decimal mark. A single
    thousands separator followed by exactly three digits is read as thousands when the
    integer part has at most three digits (`1.500` in vi); any other single separator is the
    decimal mark (`1.500` in en is 1.5).
    """
    dec, thou = rules.decimal_sep, rules.thousands_sep
    if any(not ch.isdigit() and ch not in (dec, thou) for ch in number):
        return None
    last = max(number.rfind(dec), number.rfind(thou))
    if last < 0:
        return number, ""
    sep = number[last]
    whole, frac = number[:last], number[last + 1 :]
    if sep in whole:
        return _thousands_only(number, thou) if sep == thou else None
    other = thou if sep == dec else dec
    if other in whole:
        return _mixed_reading(whole, other, frac) if sep == dec else None
    if sep == thou and len(frac) == 3 and len(whole) <= 3:
        return whole + frac, ""
    return whole, frac


def _thousands_only(number: str, thou: str) -> tuple[str, str] | None:
    """A number grouped by thousands separators alone, with no fraction."""
    if not _valid_groups(number.split(thou)):
        return None
    return number.replace(thou, ""), ""


def _mixed_reading(whole: str, other: str, frac: str) -> tuple[str, str] | None:
    """Integer part grouped by the other separator, the decimal mark already split off."""
    if not _valid_groups(whole.split(other)):
        return None
    return whole.replace(other, ""), frac


def _first_reading(number: str, rules_list: Sequence[FinanceRules]) -> tuple[str, str] | None:
    """The reading of the first enabled pack under which the number fits."""
    for rules in rules_list:
        parts = _split_number(number, rules)
        if parts is not None:
            return parts
    return None


def _amount_token(
    number: str, has_currency: bool, rules_list: Sequence[FinanceRules]
) -> str | None:
    parts = _first_reading(number, rules_list)
    if parts is None:
        return None
    whole, frac = parts
    grouped = not number.isdigit()
    if not (grouped or has_currency or len(whole) >= MIN_PLAIN_AMOUNT_DIGITS):
        return None
    token = f"amt{int(whole)}"
    frac = frac.rstrip("0")
    return f"{token}p{frac}" if frac else token


def _date_candidates(order: DateOrder) -> tuple[DateOrder, ...]:
    """Readings to try for `a/b/yyyy`: the pack's order first, then the other one."""
    if order is DateOrder.MDY:
        return (DateOrder.MDY, DateOrder.DMY)
    return (DateOrder.DMY, DateOrder.MDY)


def _calendar_token(year: int, month: int, day: int) -> str | None:
    try:
        valid = date(year, month, day)
    except ValueError:
        return None
    return f"d{valid.year:04d}{valid.month:02d}{valid.day:02d}"


def _day_first_or_month_first(match: re.Match[str], order: DateOrder) -> str | None:
    first, second = int(match.group(1)), int(match.group(3))
    year = int(match.group(4))
    for reading in _date_candidates(order):
        if reading is DateOrder.MDY:
            token = _calendar_token(year, first, second)
        else:
            token = _calendar_token(year, second, first)
        if token is not None:
            return token
    return None


def _year_first_token(match: re.Match[str]) -> str | None:
    return _calendar_token(int(match.group(1)), int(match.group(3)), int(match.group(4)))


def _word_date_token(match: re.Match[str]) -> str | None:
    return _calendar_token(int(match.group("y")), int(match.group("m")), int(match.group("d")))


def _compact_code(match: re.Match[str]) -> str:
    return re.sub(r"[^a-z0-9]", "", match.group("code").lower())


def _mask(text: str, match: re.Match[str]) -> str:
    """Replace a matched span with spaces so that later finders do not see it again."""
    return text[: match.start()] + " " * (match.end() - match.start()) + text[match.end() :]


def _keep(token: str | None, found: list[str]) -> None:
    if token is not None:
        found.append(token)


def _union(words: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(words))


class FinanceTokenizer:
    """Canonical finance tokens for text, driven by the rules of the enabled packs.

    Separators and date order come from the first enabled pack (it decides ambiguous text);
    a number that does not fit that pack is read with the next enabled pack. Currency words
    and code labels are the union of all enabled packs. Build it once at startup from
    `builtin_registry().enabled(...)` and pass it on (constructor injection).
    """

    def __init__(self, packs: Sequence[LanguagePack]) -> None:
        if not packs:
            raise LanguagePackError("finance tokens need at least one enabled language pack")
        self._rules = tuple(pack.finance for pack in packs)
        self._primary = self._rules[0]
        currency = _union(word for item in self._rules for word in item.currency_words)
        labels = _union(word for item in self._rules for word in item.code_labels)
        chars = (ch for item in self._rules for ch in (item.decimal_sep, item.thousands_sep))
        self._amounts = _amount_pattern(currency, chars)
        self._codes = _code_pattern(labels)
        triples = [item.date_words for item in self._rules if item.date_words]
        if any(len(item) != 3 for item in triples):
            raise LanguagePackError("date words must be day, month and year words")
        self._word_dates = _word_date_pattern(triples)

    def tokens(self, text: str) -> tuple[str, ...]:
        """Distinct canonical tokens in order of appearance: dates, codes, then amounts."""
        found, _rest = self._scan(text)
        return found

    def word_tokens(self, word: str) -> tuple[str, ...]:
        """Tokens for one query word, only when they account for the whole word.

        `15/03/2024`, `1.500.000` and `MST:0123456789` give their tokens. A word in which a
        finance value is only a fragment (`HĐ.01.XY1234567890`, `ABC.2024`) gives none: the
        fragment's token would be an alternative to the word and match unrelated pages.
        """
        found, rest = self._scan(word)
        if any(ch.isalnum() for ch in rest):
            return ()
        return found

    def _scan(self, text: str) -> tuple[tuple[str, ...], str]:
        """Tokens, and the text left once every finance value in it is masked out."""
        found: list[str] = []
        rest = self._collect_word_dates(to_nfc(text), found)
        rest = self._collect_dates(rest, found)
        rest = self._collect_codes(rest, found)
        rest = self._collect_amounts(rest, found)
        return tuple(dict.fromkeys(found)), rest

    def extra_tokens(self, text: str) -> str:
        """The tokens as one space-separated string, the form stored in `extra_tokens`."""
        return " ".join(self.tokens(text))

    def _collect_word_dates(self, text: str, found: list[str]) -> str:
        if self._word_dates is None:
            return text
        for match in self._word_dates.finditer(text):
            _keep(_word_date_token(match), found)
            text = _mask(text, match)
        return text

    def _collect_dates(self, text: str, found: list[str]) -> str:
        for match in _DMY_OR_MDY.finditer(text):
            _keep(_day_first_or_month_first(match, self._primary.date_order), found)
            text = _mask(text, match)
        for match in _YMD.finditer(text):
            _keep(_year_first_token(match), found)
            text = _mask(text, match)
        return text

    def _collect_codes(self, text: str, found: list[str]) -> str:
        if self._codes is None:
            return text
        for match in self._codes.finditer(text):
            found.append(_compact_code(match))
            text = _mask(text, match)
        return text

    def _collect_amounts(self, text: str, found: list[str]) -> str:
        for match in self._amounts.finditer(text):
            has_currency = match.groupdict().get("cur") is not None
            _keep(_amount_token(match.group("num"), has_currency, self._rules), found)
            text = _mask(text, match)
        return text
