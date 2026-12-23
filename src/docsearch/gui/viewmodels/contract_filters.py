"""The contract filters as the user types them, and their check into a ``ContractQuery`` (M15-T11).

The same rules as the ``contracts`` CLI: a value is a plain decimal, a day is a real ``YYYY-MM-DD``,
and the currency is used as typed (the CLI does not change its case either). An empty text means
no filter. A refused value raises :class:`FilterRefusedError` with the catalog key that says why;
nothing runs. The checks of typed values are in ``typed_filters``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_lists import ListSort
from docsearch.gui.viewmodels.typed_filters import (
    FilterRefusedError,
    amount_or_none,
    day_or_none,
    text_or_none,
)

ERROR_AMOUNT: Final = "contracts.error_amount"
ERROR_DATE: Final = "contracts.error_date"
ERROR_RANGE: Final = "contracts.error_range"


@dataclass(frozen=True, slots=True)
class ContractFilterState:
    """The editable filters. Text fields are as typed; empty text means no filter."""

    party: str = ""
    tax_code: str = ""
    value_min: str = ""
    value_max: str = ""
    date_from: str = ""
    date_to: str = ""
    end_from: str = ""
    end_to: str = ""
    currency: str = ""
    needs_checking: bool = False
    sort: ListSort = ListSort.DATE_DESC


def query_of(state: ContractFilterState, page_size: int) -> ContractQuery:
    """The query of ``state`` (first page, ``page_size`` rows); raises ``FilterRefusedError``."""
    value_min = amount_or_none(state.value_min, ERROR_AMOUNT)
    value_max = amount_or_none(state.value_max, ERROR_AMOUNT)
    date_from = day_or_none(state.date_from, ERROR_DATE)
    date_to = day_or_none(state.date_to, ERROR_DATE)
    end_from = day_or_none(state.end_from, ERROR_DATE)
    end_to = day_or_none(state.end_to, ERROR_DATE)
    try:
        return ContractQuery(
            party=text_or_none(state.party),
            tax_code=text_or_none(state.tax_code),
            value_min=value_min,
            value_max=value_max,
            date_from=date_from,
            date_to=date_to,
            end_from=end_from,
            end_to=end_to,
            currency=text_or_none(state.currency),
            needs_checking=state.needs_checking,
            sort=state.sort,
            limit=page_size,
        )
    except ValueError:
        raise FilterRefusedError(ERROR_RANGE) from None
