"""Query, row, page and detail values of the contract service (M15-T09).

``ContractQuery`` checks its own rules when it is built, so every layer that receives one can
rely on them. Amounts stay ``Decimal``, dates are calendar days. An amount the index could not
store exactly (10**15 or more, or more than two decimal places) is refused here first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from docsearch.domain.document_lists import (
    MAX_ABS_AMOUNT,
    DocumentSummary,
    ListSort,
    StoredDocument,
)

MIN_LIMIT = 1
MAX_LIMIT = 1000
_CENT = Decimal("0.01")


def _check_days(first: date | None, last: date | None, name: str) -> None:
    if first is not None and last is not None and first > last:
        raise ValueError(f"{name} from is after {name} to")


def _check_amount(amount: Decimal) -> None:
    if not amount.is_finite():
        raise ValueError("amounts must be finite numbers")
    if abs(amount) >= MAX_ABS_AMOUNT:
        raise ValueError("amounts must be below 10**15")
    if amount != amount.quantize(_CENT):
        raise ValueError("amounts must have at most two decimal places")


def _check_amounts(low: Decimal | None, high: Decimal | None) -> None:
    for amount in (low, high):
        if amount is not None:
            _check_amount(amount)
    if low is not None and high is not None and low > high:
        raise ValueError("value min is above value max")


def _check_paging(limit: int, offset: int) -> None:
    if not MIN_LIMIT <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between {MIN_LIMIT} and {MAX_LIMIT}")
    if offset < 0:
        raise ValueError("offset must not be negative")


@dataclass(frozen=True, slots=True)
class ContractQuery:
    """Filters, sort and paging of a contract list.

    Attributes:
        party: Part of a party name; accents and case are ignored. With ``tax_code`` the same
            party must match both.
        tax_code: Tax code of a party; spaces are ignored.
        date_from, date_to: Signing date range, both inclusive.
        end_from, end_to: End date range, both inclusive.
        value_min, value_max: Value range, both inclusive; below 10**15, two decimals at most.
        currency: Currency code, e.g. "VND".
        needs_checking: Only contracts with a field still to check.
        sort: Order of the list.
        limit: Rows per page, 1 to 1000.
        offset: Rows to skip, zero or more.
    """

    party: str | None = None
    tax_code: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    end_from: date | None = None
    end_to: date | None = None
    value_min: Decimal | None = None
    value_max: Decimal | None = None
    currency: str | None = None
    needs_checking: bool = False
    sort: ListSort = ListSort.DATE_DESC
    limit: int = 100
    offset: int = 0

    def __post_init__(self) -> None:
        _check_days(self.date_from, self.date_to, "signing date")
        _check_days(self.end_from, self.end_to, "end date")
        _check_amounts(self.value_min, self.value_max)
        _check_paging(self.limit, self.offset)


@dataclass(frozen=True, slots=True)
class ContractRow:
    """One contract of a list, with the values a list shows.

    Attributes:
        summary: The list columns (effective values, answers applied).
        path: Path of the contract's file.
        parties: Effective party names in index order; rejected names are left out.
        appendix_of: The contract number this appendix belongs to, or None.
    """

    summary: DocumentSummary
    path: Path
    parties: tuple[str, ...]
    appendix_of: str | None


@dataclass(frozen=True, slots=True)
class ContractPage:
    """One page of a contract list.

    Attributes:
        items: The rows of this page, in sort order.
        total: How many contracts match the filters (not only this page).
        offset: The offset this page starts at.
    """

    items: tuple[ContractRow, ...]
    total: int
    offset: int


@dataclass(frozen=True, slots=True)
class ContractCopy:
    """Another file of the same contract (a copy, M15-T22).

    Attributes:
        id: Contract ID of that file.
        path: Path of that file.
    """

    id: int
    path: Path


@dataclass(frozen=True, slots=True)
class ContractDetail:
    """One contract in full: its stored record, the row of its list columns, its copies.

    Attributes:
        stored: The record with its fields and their answers.
        row: The same values a list shows, for this contract.
        copies: The other files of the same contract, by ID; empty when there are none.
    """

    stored: StoredDocument
    row: ContractRow
    copies: tuple[ContractCopy, ...] = ()

    @property
    def path(self) -> Path:
        """Path of the contract's file."""
        return self.row.path
