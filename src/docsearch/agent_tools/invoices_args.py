"""Schema and argument checks of the ``get_invoices`` tool (M13-T16, M15-T15).

The filters, amounts, dates and sort names mean what they mean in ``docsearch invoices list``.
The CLI's option parsing lives in the CLI layer, which agent tools may not import, so the same
rules are written here over the same lower-layer pieces (``parse_decimal``, ``InvoiceQuery``).
A bad value is a ``ToolInputError`` with a plain message that never repeats the value.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Final

from docsearch.agent_tools.base import DEFAULT_LIMIT, ToolInputError, iso_day, whole_argument
from docsearch.agent_tools.list_args import (
    MAX_CURRENCY_CHARS,
    MAX_DAY_CHARS,
    MAX_TAX_CODE_CHARS,
    MAX_TEXT_CHARS,
    amount_argument,
    amount_property,
    flag_argument,
    page_properties,
    text_argument,
    text_property,
)
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period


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


def _filter_properties() -> dict[str, object]:
    return {
        "seller": text_property(
            "Part of the seller name; accents and case are ignored.", MAX_TEXT_CHARS
        ),
        "buyer": text_property(
            "Part of the buyer name; accents and case are ignored.", MAX_TEXT_CHARS
        ),
        "tax_code": text_property(
            "Seller or buyer tax code; spaces are ignored.", MAX_TAX_CODE_CHARS
        ),
        "min_total": amount_property("Lowest total, a plain number such as 1000000.50."),
        "max_total": amount_property("Highest total, a plain number (inclusive)."),
        "period": {
            "type": "string",
            "enum": [value.value for value in Period],
            "description": "Issue date in a quick period. Not with from/to.",
        },
        "from": {
            "type": "string",
            "maxLength": MAX_DAY_CHARS,
            "description": "First issue day, as YYYY-MM-DD (inclusive).",
        },
        "to": {
            "type": "string",
            "maxLength": MAX_DAY_CHARS,
            "description": "Last issue day, as YYYY-MM-DD (inclusive).",
        },
        "flagged_only": {
            "type": "boolean",
            "description": "Only invoices with a failed check.",
        },
        "currency": text_property("Currency code, for example VND or USD.", MAX_CURRENCY_CHARS),
    }


def _source_properties() -> dict[str, object]:
    return {
        "source": {
            "type": "string",
            "enum": [source.value for source in InvoiceSource],
            "description": "One source: xml (e-invoice), pdf or scan. Absent means all.",
        },
        "needs_checking": {
            "type": "boolean",
            "description": "Only PDF and scan invoices with a value still to check.",
        },
        "with_fields": {
            "type": "boolean",
            "description": (
                "Also the values read from each PDF or scan invoice, with their page and answer; "
                "only when the user allowed document text."
            ),
        },
    }


def schema() -> dict[str, object]:
    """The JSON Schema of the arguments (``additionalProperties`` false, none required)."""
    properties: dict[str, object] = {
        **_filter_properties(),
        "sort": {
            "type": "string",
            "enum": [value.value for value in InvoiceSortChoice],
            "description": (
                "Order: date-desc (default), date-asc, total-desc, total-asc or seller."
            ),
        },
        **_source_properties(),
        **page_properties("invoices"),
    }
    return {"type": "object", "additionalProperties": False, "properties": properties}


def invoice_query_of(arguments: Mapping[str, object]) -> InvoiceListQuery:
    """The ``InvoiceListQuery`` of the checked arguments; the rules of the query are its own."""
    limit = whole_argument(arguments, "limit", DEFAULT_LIMIT)
    page = whole_argument(arguments, "page", 1)
    try:
        base = InvoiceQuery(
            seller=text_argument(arguments, "seller"),
            buyer=text_argument(arguments, "buyer"),
            tax_code=text_argument(arguments, "tax_code"),
            total_min=amount_argument(arguments, "min_total"),
            total_max=amount_argument(arguments, "max_total"),
            period=_period(arguments),
            date_from=iso_day(arguments, "from"),
            date_to=iso_day(arguments, "to"),
            flagged_only=flag_argument(arguments, "flagged_only"),
            currency=text_argument(arguments, "currency"),
            sort=SORT_BY_CHOICE[_sort(arguments)],
            limit=limit,
            offset=(page - 1) * limit,
        )
        return InvoiceListQuery(
            base=base,
            sources=sources_of(arguments),
            needs_checking=flag_argument(arguments, "needs_checking"),
        )
    except ValueError as exc:
        raise ToolInputError(str(exc)) from None


def sources_of(arguments: Mapping[str, object]) -> frozenset[InvoiceSource]:
    """The one source named by ``source``; all sources when it is absent."""
    text = text_argument(arguments, "source")
    if text is None:
        return ALL_SOURCES
    return frozenset({InvoiceSource(text)})


def _period(arguments: Mapping[str, object]) -> Period | None:
    text = text_argument(arguments, "period")
    return None if text is None else Period(text)


def _sort(arguments: Mapping[str, object]) -> InvoiceSortChoice:
    text = text_argument(arguments, "sort")
    return InvoiceSortChoice.DATE_DESC if text is None else InvoiceSortChoice(text)
