"""Schema and argument checks of the ``get_invoices`` tool (M13-T16).

The filters, amounts, dates and sort names mean what they mean in ``docsearch invoices list``.
The CLI's option parsing lives in the CLI layer, which agent tools may not import, so the same
rules are written here over the same lower-layer pieces (``parse_decimal``, ``InvoiceQuery``).
A bad value is a ``ToolInputError`` with a plain message that never repeats the value.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum
from typing import Final

from docsearch.agent_tools.base import DEFAULT_LIMIT, MAX_LIMIT, ToolInputError, iso_day
from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.invoices.xml_fields import parse_decimal

MAX_TEXT_CHARS: Final = 200
MAX_TAX_CODE_CHARS: Final = 50
MAX_AMOUNT_CHARS: Final = 40
MAX_CURRENCY_CHARS: Final = 10
MAX_PAGE: Final = 10000
_TEXT_FILTERS: Final = ("seller", "buyer", "tax_code", "currency")
_AMOUNT_MESSAGE: Final = "{key} must be a plain number such as 1000 or 1000.50"


class InvoiceSortChoice(StrEnum):
    """The ``sort`` values; each maps to one ``InvoiceSort`` (same names as the CLI)."""

    DATE_DESC = "date-desc"
    DATE_ASC = "date-asc"
    TOTAL_DESC = "total-desc"
    TOTAL_ASC = "total-asc"
    SELLER = "seller"


SORT_BY_CHOICE: Final[dict[InvoiceSortChoice, InvoiceSort]] = {
    InvoiceSortChoice.DATE_DESC: InvoiceSort.DATE_DESC,
    InvoiceSortChoice.DATE_ASC: InvoiceSort.DATE_ASC,
    InvoiceSortChoice.TOTAL_DESC: InvoiceSort.TOTAL_DESC,
    InvoiceSortChoice.TOTAL_ASC: InvoiceSort.TOTAL_ASC,
    InvoiceSortChoice.SELLER: InvoiceSort.SELLER_ASC,
}


def _text_property(description: str, max_chars: int) -> dict[str, object]:
    return {"type": "string", "maxLength": max_chars, "description": description}


def _amount_property(description: str) -> dict[str, object]:
    return {"type": "string", "maxLength": MAX_AMOUNT_CHARS, "description": description}


def schema() -> dict[str, object]:
    """The JSON Schema of the arguments (``additionalProperties`` false, none required)."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "seller": _text_property("Part of the seller name; accents and case are ignored.", 200),
            "buyer": _text_property("Part of the buyer name; accents and case are ignored.", 200),
            "tax_code": _text_property("Seller or buyer tax code; spaces are ignored.", 50),
            "min_total": _amount_property("Lowest total, a plain number such as 1000000.50."),
            "max_total": _amount_property("Highest total, a plain number (inclusive)."),
            "period": {
                "type": "string",
                "enum": [value.value for value in Period],
                "description": "Issue date in a quick period. Not with from/to.",
            },
            "from": {
                "type": "string",
                "maxLength": 10,
                "description": "First issue day, as YYYY-MM-DD (inclusive).",
            },
            "to": {
                "type": "string",
                "maxLength": 10,
                "description": "Last issue day, as YYYY-MM-DD (inclusive).",
            },
            "flagged_only": {
                "type": "boolean",
                "description": "Only invoices with a failed check.",
            },
            "currency": _text_property(
                "Currency code, for example VND or USD.", MAX_CURRENCY_CHARS
            ),
            "sort": {
                "type": "string",
                "enum": [value.value for value in InvoiceSortChoice],
                "description": (
                    "Order: date-desc (default), date-asc, total-desc, total-asc or seller."
                ),
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": MAX_LIMIT,
                "default": DEFAULT_LIMIT,
                "description": f"Invoices per call, from 1 to {MAX_LIMIT}.",
            },
            "page": {
                "type": "integer",
                "minimum": 1,
                "maximum": MAX_PAGE,
                "default": 1,
                "description": "Page of invoices, starting at 1.",
            },
        },
    }


def invoice_query_of(arguments: Mapping[str, object]) -> InvoiceQuery:
    """The ``InvoiceQuery`` of the checked arguments; the rules of the query are its own."""
    limit = _whole(arguments, "limit", DEFAULT_LIMIT)
    page = _whole(arguments, "page", 1)
    try:
        return InvoiceQuery(
            seller=_text(arguments, "seller"),
            buyer=_text(arguments, "buyer"),
            tax_code=_text(arguments, "tax_code"),
            total_min=_amount(arguments, "min_total"),
            total_max=_amount(arguments, "max_total"),
            period=_period(arguments),
            date_from=iso_day(arguments, "from"),
            date_to=iso_day(arguments, "to"),
            flagged_only=_flagged(arguments),
            currency=_text(arguments, "currency"),
            sort=SORT_BY_CHOICE[_sort(arguments)],
            limit=limit,
            offset=(page - 1) * limit,
        )
    except ValueError as exc:
        raise ToolInputError(str(exc)) from None


def _whole(arguments: Mapping[str, object], key: str, default: int) -> int:
    value = arguments.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolInputError(f"{key} must be a whole number")
    return value


def _text(arguments: Mapping[str, object], key: str) -> str | None:
    """A text filter; an empty text means the filter is not set."""
    value = arguments.get(key)
    if not isinstance(value, str) or value == "":
        return None
    return value


def _amount(arguments: Mapping[str, object], key: str) -> Decimal | None:
    text = _text(arguments, key)
    if text is None:
        return None
    try:
        return parse_decimal(text, key)
    except EInvoiceInvalidError:
        raise ToolInputError(_AMOUNT_MESSAGE.format(key=key)) from None


def _period(arguments: Mapping[str, object]) -> Period | None:
    text = _text(arguments, "period")
    return None if text is None else Period(text)


def _sort(arguments: Mapping[str, object]) -> InvoiceSortChoice:
    text = _text(arguments, "sort")
    return InvoiceSortChoice.DATE_DESC if text is None else InvoiceSortChoice(text)


def _flagged(arguments: Mapping[str, object]) -> bool:
    value = arguments.get("flagged_only", False)
    if not isinstance(value, bool):
        raise ToolInputError("flagged_only must be true or false")
    return value
