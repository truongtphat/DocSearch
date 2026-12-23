"""Number and calendar reading shared by the finance tokens and the field finders (M15-T05).

``split_number`` reads one number written with one language pack's separators. ``calendar_date``
says whether year, month and day form a real date. Pure functions, no I/O. Never log the text
that is passed in.
"""

from __future__ import annotations

from datetime import date

from docsearch.text.languages.base import FinanceRules


def _valid_groups(groups: list[str]) -> bool:
    """Thousands groups: the first has 1 to 3 digits, each later one exactly 3."""
    return 1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])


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


def split_number(number: str, rules: FinanceRules) -> tuple[str, str] | None:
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


def calendar_date(year: int, month: int, day: int) -> date | None:
    """The date, or None when year, month and day do not form a real date."""
    try:
        return date(year, month, day)
    except ValueError:
        return None
