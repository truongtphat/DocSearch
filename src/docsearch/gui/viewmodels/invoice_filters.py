"""The invoice filters as the user types them, and their check into an ``InvoiceQuery`` (M13-T10).

Amounts and dates are read with the same rules as the ``invoices`` CLI: a plain decimal such as
``1000`` or ``1000.50``, and a real day written ``YYYY-MM-DD``. An empty text means no filter. A
refused value raises :class:`FilterRefusedError` with the catalog key of the message; nothing runs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.text.amounts import parse_plain_decimal

ERROR_AMOUNT: Final = "invoices.error_amount"
ERROR_DATE: Final = "invoices.error_date"
ERROR_RANGE: Final = "invoices.error_range"
_DAY_RE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")


class FilterRefusedError(ValueError):
    """A filter value is refused; ``key`` is the catalog key that says why."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


@dataclass(frozen=True, slots=True)
class InvoiceFilterState:
    """The editable filters. Text fields are as typed; empty text means no filter."""

    seller: str = ""
    buyer: str = ""
    tax_code: str = ""
    total_min: str = ""
    total_max: str = ""
    date_from: str = ""
    date_to: str = ""
    period: Period | None = None
    flagged_only: bool = False
    currency: str = ""
    sort: InvoiceSort = InvoiceSort.DATE_DESC


def _text(value: str) -> str | None:
    """The stripped text, or None when it is empty."""
    stripped = value.strip()
    return stripped or None


def _amount(value: str) -> Decimal | None:
    text = _text(value)
    if text is None:
        return None
    parsed = parse_plain_decimal(text)
    if parsed is None:
        raise FilterRefusedError(ERROR_AMOUNT)
    return parsed


def _day(value: str) -> date | None:
    text = _text(value)
    if text is None:
        return None
    if _DAY_RE.fullmatch(text) is None:
        raise FilterRefusedError(ERROR_DATE)
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise FilterRefusedError(ERROR_DATE) from None


def query_of(state: InvoiceFilterState, page_size: int) -> InvoiceQuery:
    """The query of ``state`` (first page, ``page_size`` rows); raises ``FilterRefusedError``."""
    total_min = _amount(state.total_min)
    total_max = _amount(state.total_max)
    date_from = _day(state.date_from)
    date_to = _day(state.date_to)
    try:
        return InvoiceQuery(
            seller=_text(state.seller),
            buyer=_text(state.buyer),
            tax_code=_text(state.tax_code),
            total_min=total_min,
            total_max=total_max,
            period=state.period,
            date_from=date_from,
            date_to=date_to,
            flagged_only=state.flagged_only,
            currency=_text(state.currency.upper()),
            sort=state.sort,
            limit=page_size,
        )
    except ValueError:
        raise FilterRefusedError(ERROR_RANGE) from None
