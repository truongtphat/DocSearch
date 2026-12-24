"""Search keys and minor units of invoices (M13-T05, M15-T28).

``to_minor`` and ``from_minor`` convert amounts to integer minor units (sort and range keys).
The ``*_key`` functions give the forms that search compares: a serial and a number keep their
meaning when white space differs, and a tax code is kept with its spaces removed.
Migration 0015 writes the same keys in SQL: the white space it removes is listed there.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

_MINOR_SCALE = 2


def to_minor(amount: Decimal) -> int:
    """Integer minor units (amount x 100, rounded half up). A sort and range key only."""
    if not amount.is_finite():
        raise ValueError("amount must be a finite number")
    return int(amount.scaleb(_MINOR_SCALE).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def from_minor(minor: int) -> Decimal:
    """Inverse of :func:`to_minor`, with two decimal places."""
    return Decimal(minor).scaleb(-_MINOR_SCALE)


def strip_tax_code(code: str | None) -> str | None:
    """The search key of a tax code: all whitespace removed; a blank or missing code is None."""
    if code is None:
        return None
    compact = "".join(code.split())
    return compact or None


def _without_space(text: str) -> str:
    """The text with every character that ``str.isspace()`` accepts removed."""
    return "".join(char for char in text if not char.isspace())


def serial_key(serial: str | None) -> str | None:
    """Search form of an invoice serial: upper case, white space removed; None when empty."""
    if serial is None:
        return None
    return _without_space(serial).upper() or None


def number_key(number: str | None) -> str | None:
    """Search form of an invoice number: white space and leading zeros removed ("000" is "0")."""
    if number is None:
        return None
    compact = _without_space(number)
    if not compact:
        return None
    return compact.lstrip("0") or "0"
