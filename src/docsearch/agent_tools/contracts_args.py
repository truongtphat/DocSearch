"""Schema and argument checks of the ``get_contracts`` tool (M15-T15).

The filters, amounts, dates, sort names and limits mean what they mean in
``docsearch contracts list``. The CLI's option parsing lives in the CLI layer, which agent tools may
not import, so the same rules are written here over the same lower-layer pieces. A rule the query
refuses (``ContractQuery``) becomes a ``ToolInputError``; its messages never repeat a value.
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
from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_lists import ListSort


class ContractSortChoice(StrEnum):
    """The ``sort`` values; each maps to one ``ListSort`` (same names as the CLI)."""

    DATE_DESC = "date-desc"
    DATE_ASC = "date-asc"
    VALUE_DESC = "value-desc"
    VALUE_ASC = "value-asc"
    END_ASC = "end-asc"


SORT_BY_CHOICE: Final[dict[ContractSortChoice, ListSort]] = {
    ContractSortChoice.DATE_DESC: ListSort.DATE_DESC,
    ContractSortChoice.DATE_ASC: ListSort.DATE_ASC,
    ContractSortChoice.VALUE_DESC: ListSort.VALUE_DESC,
    ContractSortChoice.VALUE_ASC: ListSort.VALUE_ASC,
    ContractSortChoice.END_ASC: ListSort.END_ASC,
}

_WITH_FIELDS_NOTE: Final = "only when the user allowed document text."


def _day_property(description: str) -> dict[str, object]:
    return {"type": "string", "maxLength": MAX_DAY_CHARS, "description": description}


def _filter_properties() -> dict[str, object]:
    return {
        "party": text_property(
            "Part of a party name; accents and case are ignored.", MAX_TEXT_CHARS
        ),
        "tax_code": text_property("Tax code of a party; spaces are ignored.", MAX_TAX_CODE_CHARS),
        "min_value": amount_property("Lowest value, a plain number such as 1000000.50."),
        "max_value": amount_property("Highest value, a plain number (inclusive)."),
        "from": _day_property("First signing day, as YYYY-MM-DD (inclusive)."),
        "to": _day_property("Last signing day, as YYYY-MM-DD (inclusive)."),
        "ends_from": _day_property("First end day, as YYYY-MM-DD (inclusive)."),
        "ends_to": _day_property("Last end day, as YYYY-MM-DD (inclusive)."),
        "currency": text_property("Currency code, for example VND or USD.", MAX_CURRENCY_CHARS),
        "needs_checking": {
            "type": "boolean",
            "description": "Only contracts with a value or field still to check.",
        },
        "with_fields": {
            "type": "boolean",
            "description": (
                "Also the values read from each contract, with their page and answer; "
                + _WITH_FIELDS_NOTE
            ),
        },
    }


def schema() -> dict[str, object]:
    """The JSON Schema of the arguments (``additionalProperties`` false, none required)."""
    properties: dict[str, object] = {
        **_filter_properties(),
        "sort": {
            "type": "string",
            "enum": [value.value for value in ContractSortChoice],
            "description": (
                "Order: date-desc (default), date-asc, value-desc, value-asc or end-asc."
            ),
        },
        **page_properties("contracts"),
    }
    return {"type": "object", "additionalProperties": False, "properties": properties}


def contract_query_of(arguments: Mapping[str, object]) -> ContractQuery:
    """The ``ContractQuery`` of the checked arguments; a refused rule is a ToolInputError."""
    limit = whole_argument(arguments, "limit", DEFAULT_LIMIT)
    page = whole_argument(arguments, "page", 1)
    try:
        return ContractQuery(
            party=text_argument(arguments, "party"),
            tax_code=text_argument(arguments, "tax_code"),
            value_min=amount_argument(arguments, "min_value"),
            value_max=amount_argument(arguments, "max_value"),
            date_from=iso_day(arguments, "from"),
            date_to=iso_day(arguments, "to"),
            end_from=iso_day(arguments, "ends_from"),
            end_to=iso_day(arguments, "ends_to"),
            currency=text_argument(arguments, "currency"),
            needs_checking=flag_argument(arguments, "needs_checking"),
            sort=SORT_BY_CHOICE[_sort(arguments)],
            limit=limit,
            offset=(page - 1) * limit,
        )
    except ValueError as exc:
        raise ToolInputError(str(exc)) from None


def _sort(arguments: Mapping[str, object]) -> ContractSortChoice:
    text = text_argument(arguments, "sort")
    return ContractSortChoice.DATE_DESC if text is None else ContractSortChoice(text)
