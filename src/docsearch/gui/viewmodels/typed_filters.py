"""The typed filter values shared by the invoices and the contracts views (M15-T11).

A text is kept as typed; an empty one means no filter. An amount is a plain decimal such as
``1000`` or ``1000.50``, and a day is a real calendar day written ``YYYY-MM-DD``. A refused value
raises :class:`FilterRefusedError` with the catalog key that says why; the caller passes that key.
No rule about a query lives here.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.text.amounts import parse_plain_decimal

_DAY_RE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")


class FilterRefusedError(ValueError):
    """A filter value is refused; ``key`` is the catalog key that says why."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def text_or_none(value: str) -> str | None:
    """The stripped text, or None when it is empty."""
    stripped = value.strip()
    return stripped or None


def amount_or_none(value: str, error_key: str) -> Decimal | None:
    """The plain decimal of ``value``; None when empty; refused with ``error_key`` otherwise."""
    text = text_or_none(value)
    if text is None:
        return None
    parsed = parse_plain_decimal(text)
    if parsed is None:
        raise FilterRefusedError(error_key)
    return parsed


def day_or_none(value: str, error_key: str) -> date | None:
    """The real day of ``value`` (YYYY-MM-DD); None when empty; refused with ``error_key``."""
    text = text_or_none(value)
    if text is None:
        return None
    if _DAY_RE.fullmatch(text) is None:
        raise FilterRefusedError(error_key)
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise FilterRefusedError(error_key) from None
