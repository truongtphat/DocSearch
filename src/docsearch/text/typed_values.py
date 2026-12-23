"""Typed readings of dates and amounts from text (moved from the owner's field sheet, M15-T10).

``parse_date`` reads ``DD/MM/YYYY`` or ``YYYY-MM-DD``; ``parse_amount`` reads a plain number or
one that uses ``.`` or ``,`` as thousands and decimal separators. ``1.250`` (one separator, three
digits) is thousands only for VND. Both raise ``ValueError`` with a fixed reason that never
contains the text given.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Final

VND: Final = "vnd"

_DATE_DMY = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_DATE_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_DIGITS = re.compile(r"\d+")
_SINGLE_GROUP = re.compile(r"\d+[.,]\d{3}")
_DECIMAL = re.compile(r"\d+[.,]\d{1,2}")
_GROUPED = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
_MIXED = re.compile(r"(\d{1,3}(?:[.,]\d{3})+)([.,])(\d{1,2})")
_SEPARATOR = re.compile(r"[.,]")
_WHITESPACE = re.compile(r"\s+")


def parse_date(text: str) -> date:
    """Parse ``DD/MM/YYYY`` or ``YYYY-MM-DD``. Raises ValueError with a fixed reason."""
    value = text.strip()
    dmy = _DATE_DMY.fullmatch(value)
    if dmy is not None:
        day, month, year = (int(part) for part in dmy.groups())
    else:
        iso = _DATE_ISO.fullmatch(value)
        if iso is None:
            raise ValueError("not a date")
        year, month, day = (int(part) for part in iso.groups())
    try:
        return date(year, month, day)
    except ValueError:
        raise ValueError("not a valid date") from None


def _grouped_value(sign: str, digits: str) -> Decimal:
    separators = set(_SEPARATOR.findall(digits))
    if len(separators) != 1:
        raise ValueError("mixed separators in an amount")
    return Decimal(sign + _SEPARATOR.sub("", digits))


def _mixed_value(sign: str, match: re.Match[str]) -> Decimal:
    whole, decimal_sep, fraction = match.groups()
    thousands_sep = "," if decimal_sep == "." else "."
    if set(_SEPARATOR.findall(whole)) != {thousands_sep}:
        raise ValueError("mixed separators in an amount")
    return Decimal(f"{sign}{_SEPARATOR.sub('', whole)}.{fraction}")


def parse_amount(text: str, currency: str | None) -> Decimal:
    """Parse an amount such as ``1.250.000``, ``1,250,000``, ``12500.00`` or ``12500``.

    ``1.250`` (one separator, three digits) is thousands for VND and an error for any other
    currency, including an unknown one. Raises ValueError with a fixed reason.
    """
    body = _WHITESPACE.sub("", text)
    sign = "-" if body.startswith("-") else ""
    digits = body.removeprefix("-")
    if _DIGITS.fullmatch(digits):
        return Decimal(sign + digits)
    if _SINGLE_GROUP.fullmatch(digits):
        if currency is None or currency.casefold() != VND:
            raise ValueError("ambiguous amount: thousands only for VND")
        return Decimal(sign + _SEPARATOR.sub("", digits))
    if _DECIMAL.fullmatch(digits):
        return Decimal(sign + digits.replace(",", "."))
    if _GROUPED.fullmatch(digits):
        return _grouped_value(sign, digits)
    mixed = _MIXED.fullmatch(digits)
    if mixed is not None:
        return _mixed_value(sign, mixed)
    raise ValueError("not an amount")
