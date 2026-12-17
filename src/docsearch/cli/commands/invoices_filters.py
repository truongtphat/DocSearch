"""The options of the ``invoices`` commands and their checks (M13-T09).

The options are plain values as typed. ``build_query`` turns them into an ``InvoiceQuery``, which
checks its own rules; a value it refuses, or an amount that is not a plain decimal or a date that
is not a real day, is a usage error (exit 2) with a plain message. No rule lives here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import NoReturn

import typer

from docsearch.cli.output import ExitCode, print_error
from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.invoices.xml_fields import parse_decimal

DEFAULT_LIMIT = 50
MAX_LIMIT = 1000
_DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class SortChoice(StrEnum):
    """The ``--sort`` values; each maps to one ``InvoiceSort``."""

    DATE_DESC = "date-desc"
    DATE_ASC = "date-asc"
    TOTAL_DESC = "total-desc"
    TOTAL_ASC = "total-asc"
    SELLER = "seller"


SORT_BY_CHOICE: dict[SortChoice, InvoiceSort] = {
    SortChoice.DATE_DESC: InvoiceSort.DATE_DESC,
    SortChoice.DATE_ASC: InvoiceSort.DATE_ASC,
    SortChoice.TOTAL_DESC: InvoiceSort.TOTAL_DESC,
    SortChoice.TOTAL_ASC: InvoiceSort.TOTAL_ASC,
    SortChoice.SELLER: InvoiceSort.SELLER_ASC,
}


@dataclass(frozen=True, slots=True)
class Filters:
    """The filter, sort and paging options as typed on the command line."""

    seller: str | None
    buyer: str | None
    tax_code: str | None
    minimum: str | None
    maximum: str | None
    period: Period | None
    date_from: str | None
    date_to: str | None
    flagged: bool
    currency: str | None
    sort: SortChoice
    limit: int
    offset: int


def usage_error(message: str) -> NoReturn:
    print_error(message)
    raise typer.Exit(code=ExitCode.USAGE)


def _day(text: str | None, option: str) -> date | None:
    if text is None:
        return None
    if _DAY_RE.fullmatch(text) is None:
        raise ValueError(f"{option} must be a date as YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{option} must be a real date as YYYY-MM-DD") from exc


def _amount(text: str | None, option: str) -> Decimal | None:
    if text is None:
        return None
    try:
        return parse_decimal(text, option)
    except EInvoiceInvalidError as exc:
        raise ValueError(f"{option} must be a plain number such as 1000 or 1000.50") from exc


def build_query(filters: Filters) -> InvoiceQuery:
    """The ``InvoiceQuery`` of the options; a refused value is a usage error (exit 2)."""
    try:
        return InvoiceQuery(
            seller=filters.seller,
            buyer=filters.buyer,
            tax_code=filters.tax_code,
            total_min=_amount(filters.minimum, "--min"),
            total_max=_amount(filters.maximum, "--max"),
            period=filters.period,
            date_from=_day(filters.date_from, "--from"),
            date_to=_day(filters.date_to, "--to"),
            flagged_only=filters.flagged,
            currency=filters.currency,
            sort=SORT_BY_CHOICE[filters.sort],
            limit=filters.limit,
            offset=filters.offset,
        )
    except ValueError as exc:
        usage_error(str(exc))
