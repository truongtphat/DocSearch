"""Money text for people and plain decimal parsing (M13-T10). Pure functions, no I/O.

Thousands are separated with ``.`` and decimals with ``,``; VND has no decimals. The invoice
CLI and the desktop app show money this way. Amounts are exact ``Decimal`` values, never float.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

ZERO_DIGITS_CURRENCY: Final = "VND"
_PLAIN_DECIMAL_RE: Final = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")


def format_amount(value: Decimal, currency: str) -> str:
    """Text for people: thousands with ``.``, decimals with ``,``; VND has none."""
    digits = 0 if currency == ZERO_DIGITS_CURRENCY else 2
    rounded = value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    whole, _, fraction = f"{abs(rounded):f}".partition(".")
    text = f"{int(whole):,}".replace(",", ".")
    if digits:
        text += f",{fraction}"
    return f"-{text}" if rounded < 0 else text


def parse_plain_decimal(text: str) -> Decimal | None:
    """The value of a plain number such as ``1000`` or ``-1000.50``; None for any other text.

    No exponent (``1e3``), no thousands separator (``1,000``) and no words are accepted.
    """
    if _PLAIN_DECIMAL_RE.fullmatch(text) is None:
        return None
    return Decimal(text)
