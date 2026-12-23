"""Date finder (M15-T05): dates written in the forms of Vietnamese and English papers.

Forms: "ngày 05 tháng 3 năm 2026" (accents optional, over a line break, dots or spaces before the
numbers as in filled forms), "05/03/2026", "05-03-2026", "05.03.2026", "2026-03-05", "5 March
2026" and "March 5, 2026". Slashed, dotted and dashed dates are read day first. When both
readings of such a date are valid and the page has English words, the find is kept as day first
with the doubt ``ambiguous_date``. Years outside 1990-2100, impossible dates and blanks give
nothing. OCR letters are read as digits only through ``repair_digits``. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import (
    AMBIGUOUS_DATE,
    DIGIT_REPAIRED,
    Found,
    make_found,
    repair_digits,
)
from docsearch.fields.matching import fold
from docsearch.text.numbers import calendar_date

MIN_YEAR: Final = 1990
MAX_YEAR: Final = 2100

_MONTHS: Final[dict[str, int]] = {
    name: number
    for number, name in enumerate(
        (
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ),
        start=1,
    )
}
_ENGLISH_WORDS_RE: Final = re.compile(
    r"(?<!\w)(contract|agreement|party|parties|between|effective|signed|dated|date)(?!\w)"
)
# Words of Vietnamese contract text, folded; none of them is part of a name or an address.
_VIETNAMESE_WORDS_RE: Final = re.compile(r"(?<!\w)(?:ngay|hop dong|dieu \d|can cu|hieu luc)(?!\w)")
# Numbers may hold OCR letters; they are checked by ``repair_digits`` before use.
_OCR_DIGIT: Final = "[0-9oil|sb]"
_WORD_DATE_RE: Final = re.compile(
    r"(?<!\w)ngay[\s.\u2026]*(?P<d>"
    + _OCR_DIGIT
    + r"{1,2})[\s.]*thang[\s.]*(?P<m>"
    + _OCR_DIGIT
    + r"{1,2})[\s.]*nam[\s.]*(?P<y>"
    + _OCR_DIGIT
    + r"{4})(?!\w)"
)
_SEPARATED_RE: Final = re.compile(
    r"(?<![\w|])(?P<all>"
    + _OCR_DIGIT
    + r"{1,2}(?P<sep>[./-])"
    + _OCR_DIGIT
    + r"{1,2}(?P=sep)"
    + _OCR_DIGIT
    + r"{4})(?!\w)"
)
_ISO_RE: Final = re.compile(
    r"(?<![\w|])(?P<all>"
    + _OCR_DIGIT
    + r"{4}-"
    + _OCR_DIGIT
    + r"{1,2}-"
    + _OCR_DIGIT
    + r"{1,2})(?!\w)"
)
_EN_DAY_FIRST_RE: Final = re.compile(
    r"(?<!\w)(?P<d>\d{1,2})(?:st|nd|rd|th)?\s+(?P<m>[a-z]+)(?:\s+|,\s*)(?P<y>\d{4})(?!\w)"
)
_EN_MONTH_FIRST_RE: Final = re.compile(
    r"(?<!\w)(?P<m>[a-z]+)\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?(?:\s+|,\s*)(?P<y>\d{4})(?!\w)"
)
_SEPARATED_PARTS_RE: Final = re.compile(r"(\d{1,2})([./-])(\d{1,2})\2(\d{4})")
_ISO_PARTS_RE: Final = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")


def _in_range(year: int, month: int, day: int) -> date | None:
    """The date when the year is in range and the day exists, else None."""
    if not MIN_YEAR <= year <= MAX_YEAR:
        return None
    return calendar_date(year, month, day)


def _english_page(page: PageText) -> bool:
    """True when the page holds English words of a contract or a dated line and no Vietnamese ones.

    A bilingual page ("Contract No.:" beside "ngày") writes its dates day first. Accents alone
    prove nothing: an English contract holds Vietnamese names and addresses.
    """
    folded = fold(page.text)
    return (
        _ENGLISH_WORDS_RE.search(folded) is not None and _VIETNAMESE_WORDS_RE.search(folded) is None
    )


def _repaired(page: PageText, spans: list[tuple[int, int]]) -> tuple[list[str], list[str]] | None:
    """The digit groups at ``spans`` read with OCR repair; None when a group cannot be read."""
    raws = [page.text[start:end] for start, end in spans]
    result = repair_digits(raws)
    if result is None:
        return None
    parts, changed = result
    return list(parts), [DIGIT_REPAIRED] if changed else []


def _word_date(page: PageText, match: re.Match[str]) -> Found | None:
    spans = [match.span(name) for name in ("d", "m", "y")]
    fixed = _repaired(page, spans)
    if fixed is None:
        return None
    (day, month, year), doubts = fixed
    value = _in_range(int(year), int(month), int(day))
    if value is None:
        return None
    return make_found(value, page, match.start(), match.end(), doubts)


def _separated(page: PageText, match: re.Match[str], english: bool) -> Found | None:
    fixed = _repaired(page, [match.span("all")])
    if fixed is None:
        return None
    (text,), doubts = fixed
    parts = _SEPARATED_PARTS_RE.fullmatch(text)
    if parts is None:
        return None
    first, second, year = int(parts.group(1)), int(parts.group(3)), int(parts.group(4))
    day_first = _in_range(year, second, first)
    if day_first is None:
        return None
    if english and _in_range(year, first, second) is not None:
        doubts.append(AMBIGUOUS_DATE)
    return make_found(day_first, page, match.start(), match.end(), doubts)


def _iso(page: PageText, match: re.Match[str]) -> Found | None:
    fixed = _repaired(page, [match.span("all")])
    if fixed is None:
        return None
    (text,), doubts = fixed
    parts = _ISO_PARTS_RE.fullmatch(text)
    if parts is None:
        return None
    value = _in_range(int(parts.group(1)), int(parts.group(2)), int(parts.group(3)))
    if value is None:
        return None
    return make_found(value, page, match.start(), match.end(), doubts)


def _english(
    page: PageText, match: re.Match[str], month_name: str, day: str, year: str
) -> Found | None:
    month = _MONTHS.get(month_name)
    if month is None:
        return None
    value = _in_range(int(year), month, int(day))
    if value is None:
        return None
    return make_found(value, page, match.start(), match.end())


_DIGIT_BEFORE_RE: Final = re.compile(r"(?:\d[^\S\n]?|\d[./-])$")
_DIGIT_AFTER_RE: Final = re.compile(r"(?:[^\S\n]?\d|[./-]\d)")


def _fragment_around(folded: str, start: int, end: int) -> bool:
    """True when the date is part of a longer number: a digit, a digit and one space, or a digit
    and a separator stand just before it or just after it ("1 5/03/2026", "15/5/03/2026"). A date
    that starts with "ngày" cannot have lost a digit in front: "số 45 ngày 12 tháng 3 năm 2020"."""
    starts_with_word = folded.startswith("ngay", start)
    before = (
        not starts_with_word
        and _DIGIT_BEFORE_RE.search(folded[max(0, start - 3) : start]) is not None
    )
    return before or _DIGIT_AFTER_RE.match(folded, end) is not None


def _collect(
    page: PageText,
    pattern: re.Pattern[str],
    read: Callable[[re.Match[str]], Found | None],
) -> list[Found]:
    found: list[Found] = []
    folded = fold(page.text)
    for match in pattern.finditer(folded):
        if _fragment_around(folded, match.start(), match.end()):
            continue
        item = read(match)
        if item is not None:
            found.append(item)
    return found


def find_dates(page: PageText) -> tuple[Found, ...]:
    """Every date of the page in the forms above, in page order."""
    english = _english_page(page)
    found: list[Found] = []
    found += _collect(page, _WORD_DATE_RE, lambda m: _word_date(page, m))
    found += _collect(page, _SEPARATED_RE, lambda m: _separated(page, m, english))
    found += _collect(page, _ISO_RE, lambda m: _iso(page, m))
    found += _collect(page, _EN_DAY_FIRST_RE, lambda m: _english(page, m, m["m"], m["d"], m["y"]))
    found += _collect(page, _EN_MONTH_FIRST_RE, lambda m: _english(page, m, m["m"], m["d"], m["y"]))
    return tuple(sorted(found, key=lambda item: item.span.start))
