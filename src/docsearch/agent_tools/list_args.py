"""Argument helpers shared by the list tools (``get_invoices``, ``get_contracts``) (M15-T15).

The schema entries, the checks of a text, amount or flag argument and the paging entries are the
same for every list. A bad value is a ``ToolInputError`` with a plain message that never repeats
the value. The rules of a query are the query's own (``InvoiceQuery``, ``ContractQuery``).
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Final

from docsearch.agent_tools.base import DEFAULT_LIMIT, MAX_LIMIT, ToolInputError
from docsearch.common.errors import EInvoiceInvalidError
from docsearch.invoices.xml_fields import parse_decimal

MAX_TEXT_CHARS: Final = 200
MAX_TAX_CODE_CHARS: Final = 50
MAX_AMOUNT_CHARS: Final = 40
MAX_CURRENCY_CHARS: Final = 10
MAX_DAY_CHARS: Final = 10
MAX_PAGE: Final = 10000
_AMOUNT_MESSAGE: Final = "{key} must be a plain number such as 1000 or 1000.50"


def text_property(description: str, max_chars: int) -> dict[str, object]:
    """The schema entry of a text argument with its length limit."""
    return {"type": "string", "maxLength": max_chars, "description": description}


def amount_property(description: str) -> dict[str, object]:
    """The schema entry of an amount argument: a plain decimal written as text."""
    return {"type": "string", "maxLength": MAX_AMOUNT_CHARS, "description": description}


def page_properties(noun: str) -> dict[str, object]:
    """The ``limit`` and ``page`` schema entries of a list; ``noun`` is plural, e.g. invoices."""
    return {
        "limit": {
            "type": "integer",
            "minimum": 1,
            "maximum": MAX_LIMIT,
            "default": DEFAULT_LIMIT,
            "description": f"{noun[:1].upper()}{noun[1:]} per call, from 1 to {MAX_LIMIT}.",
        },
        "page": {
            "type": "integer",
            "minimum": 1,
            "maximum": MAX_PAGE,
            "default": 1,
            "description": f"Page of {noun}, starting at 1.",
        },
    }


def text_argument(arguments: Mapping[str, object], key: str) -> str | None:
    """A text argument; an empty or absent text means the filter is not set."""
    value = arguments.get(key)
    if not isinstance(value, str) or value == "":
        return None
    return value


def amount_argument(arguments: Mapping[str, object], key: str) -> Decimal | None:
    """An amount argument as an exact decimal; None when not set, ToolInputError when not plain."""
    text = text_argument(arguments, key)
    if text is None:
        return None
    try:
        return parse_decimal(text, key)
    except EInvoiceInvalidError:
        raise ToolInputError(_AMOUNT_MESSAGE.format(key=key)) from None


def flag_argument(arguments: Mapping[str, object], key: str) -> bool:
    """A true or false argument; false when absent."""
    value = arguments.get(key, False)
    if not isinstance(value, bool):
        raise ToolInputError(f"{key} must be true or false")
    return value
