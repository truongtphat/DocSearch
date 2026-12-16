"""Shared amount and rate helpers of the invoice checks (M13-T04). Pure functions, no I/O.

The unit of a currency is one dong (VND) or one cent (every other currency). Rounding is
half up. Rates are read in one place: ``parse_rate`` is used by the VAT-rate and rate-sum rules.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

EXEMPT_RATES: Final = frozenset({"KCT", "KKKNT"})
_PERCENT: Final = Decimal(100)
_NUMERIC_RATES: Final[dict[str, Decimal]] = {
    "0%": Decimal(0),
    "5%": Decimal(5),
    "8%": Decimal(8),
    "10%": Decimal(10),
}
_OTHER_RATE_RE: Final = re.compile(r"KHAC:([0-9]+(?:\.[0-9]+)?)%")


def unit(currency: str) -> Decimal:
    """The smallest amount of a currency: 1 for VND, 0.01 otherwise."""
    return Decimal(1) if currency == "VND" else Decimal("0.01")


def round_unit(value: Decimal, currency: str) -> Decimal:
    """Round to the currency unit, half up."""
    return value.quantize(unit(currency), rounding=ROUND_HALF_UP)


def minor_units(value: Decimal, currency: str) -> int:
    """The amount rounded to the currency unit, counted in that unit (dong or cents)."""
    rounded = round_unit(value, currency)
    return int(rounded) if currency == "VND" else int(rounded.scaleb(2))


def percent_of(amount: Decimal, rate: Decimal) -> Decimal:
    """``amount`` times a rate given in percent (10 means 10%)."""
    return amount * rate / _PERCENT


def parse_rate(text: str) -> Decimal | None:
    """The percentage of a numeric VAT rate: "10%" -> 10, "KHAC:3.5%" -> 3.5.

    None for the exempt rates (KCT, KKKNT) and for any other text, such as "7%".
    """
    if text in _NUMERIC_RATES:
        return _NUMERIC_RATES[text]
    match = _OTHER_RATE_RE.fullmatch(text)
    return Decimal(match.group(1)) if match else None


def decimal_text(value: Decimal) -> str:
    """Plain decimal text for a flag value, never exponent notation."""
    return format(value, "f")
