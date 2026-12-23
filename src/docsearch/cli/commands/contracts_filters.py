"""The options of the ``contracts`` commands and their checks (M15-T09).

The options are plain values as typed. ``build_query`` turns them into a ``ContractQuery``, which
checks its own rules; a value it refuses, a date that is not a real day, or an amount that is not
a plain decimal is a usage error (exit 2) with a plain message. No rule lives here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from docsearch.cli.commands.filter_values import parse_amount, parse_day, usage_error
from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_lists import ListSort

DEFAULT_LIMIT = 50
MAX_LIMIT = 1000


class ContractSortChoice(StrEnum):
    """The ``--sort`` values; each maps to one ``ListSort``."""

    DATE_DESC = "date-desc"
    DATE_ASC = "date-asc"
    VALUE_DESC = "value-desc"
    VALUE_ASC = "value-asc"
    END_ASC = "end-asc"


SORT_BY_CHOICE: dict[ContractSortChoice, ListSort] = {
    ContractSortChoice.DATE_DESC: ListSort.DATE_DESC,
    ContractSortChoice.DATE_ASC: ListSort.DATE_ASC,
    ContractSortChoice.VALUE_DESC: ListSort.VALUE_DESC,
    ContractSortChoice.VALUE_ASC: ListSort.VALUE_ASC,
    ContractSortChoice.END_ASC: ListSort.END_ASC,
}


@dataclass(frozen=True, slots=True)
class ContractFilters:
    """The filter, sort and paging options as typed on the command line."""

    party: str | None
    tax_code: str | None
    minimum: str | None
    maximum: str | None
    date_from: str | None
    date_to: str | None
    ends_from: str | None
    ends_to: str | None
    currency: str | None
    needs_checking: bool
    sort: ContractSortChoice
    limit: int
    offset: int


def build_query(filters: ContractFilters) -> ContractQuery:
    """The ``ContractQuery`` of the options; a refused value is a usage error (exit 2)."""
    try:
        return ContractQuery(
            party=filters.party,
            tax_code=filters.tax_code,
            value_min=parse_amount(filters.minimum, "--min"),
            value_max=parse_amount(filters.maximum, "--max"),
            date_from=parse_day(filters.date_from, "--from"),
            date_to=parse_day(filters.date_to, "--to"),
            end_from=parse_day(filters.ends_from, "--ends-from"),
            end_to=parse_day(filters.ends_to, "--ends-to"),
            currency=filters.currency,
            needs_checking=filters.needs_checking,
            sort=SORT_BY_CHOICE[filters.sort],
            limit=filters.limit,
            offset=filters.offset,
        )
    except ValueError as exc:
        usage_error(str(exc))
