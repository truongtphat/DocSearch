"""Plain values the contracts view shows (M15-T11): one list row, totals, a contract in full.

Each builder turns one domain value into strings the view can show as they are. Amounts are money
text, the same as the invoices view; no value is computed or summed here. A missing text or amount
is the word of ``contracts.none``. The reading order of the fields is the record's own order, which
is the order the ``contracts show`` command uses. The field views are in ``field_views`` and are
re-exported here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from types import MappingProxyType
from typing import Final

from docsearch.domain.contract_query import ContractDetail, ContractRow
from docsearch.domain.document_fields import RecordSource
from docsearch.domain.document_lists import DocumentTotals
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.field_views import (
    NONE_KEY,
    FieldView,
    currency_of,
    field_view,
    money_text,
)
from docsearch.text.amounts import format_amount

_SOURCE_KEYS: Final[MappingProxyType[RecordSource, str]] = MappingProxyType(
    {
        RecordSource.TEXT: "contracts.source_text",
        RecordSource.SCAN: "contracts.source_scan",
        RecordSource.WORD: "contracts.source_word",
    }
)

__all__ = [
    "NONE_KEY",
    "ContractDetailView",
    "ContractListView",
    "ContractRowView",
    "ContractTotalsView",
    "FieldView",
    "currency_of",
    "detail_view",
    "field_view",
    "row_of",
    "totals_row",
]


@dataclass(frozen=True, slots=True)
class ContractRowView:
    """One row of the list. ``value_settled`` is False when the value is left out of the totals."""

    id: int
    number_text: str
    date_text: str
    parties: tuple[str, ...]
    value_text: str
    currency: str | None
    value_settled: bool
    end_date_text: str
    to_check: int
    copies: int
    appendix_of: str | None


@dataclass(frozen=True, slots=True)
class ContractTotalsView:
    """The totals of one currency, as the service counted them."""

    currency: str
    count: int
    total_text: str
    to_check: int
    copies: int


@dataclass(frozen=True, slots=True)
class ContractListView:
    """What the list shows: one page of rows, the totals, and whether a read is running."""

    rows: tuple[ContractRowView, ...] = ()
    total: int = 0
    page: int = 0
    page_count: int = 1
    totals: tuple[ContractTotalsView, ...] = ()
    loading: bool = False


@dataclass(frozen=True, slots=True)
class ContractDetailView:
    """One contract in full: its file, its copies and every field."""

    id: int
    number_text: str
    title_text: str
    file_name: str
    path: str
    source_key: str
    copies: tuple[str, ...]
    fields: tuple[FieldView, ...]


def _or_none(catalog: Catalog, text: str | None) -> str:
    return catalog.t(NONE_KEY) if text is None else text


def _iso_or_none(catalog: Catalog, day: date | None) -> str:
    return catalog.t(NONE_KEY) if day is None else day.isoformat()


def row_of(row: ContractRow, catalog: Catalog) -> ContractRowView:
    """The list row of one contract."""
    item = row.summary
    return ContractRowView(
        id=item.id,
        number_text=_or_none(catalog, item.number),
        date_text=_iso_or_none(catalog, item.main_date),
        parties=row.parties,
        value_text=money_text(catalog, item.value, item.currency),
        currency=item.currency,
        value_settled=item.value_settled,
        end_date_text=_iso_or_none(catalog, item.end_date),
        to_check=item.check_count,
        copies=item.copies,
        appendix_of=row.appendix_of,
    )


def totals_row(totals: DocumentTotals) -> ContractTotalsView:
    """The totals row of one currency."""
    return ContractTotalsView(
        currency=totals.currency,
        count=totals.count,
        total_text=format_amount(totals.total, totals.currency),
        to_check=totals.to_check,
        copies=totals.copies,
    )


def detail_view(detail: ContractDetail, catalog: Catalog) -> ContractDetailView:
    """The whole contract as the view shows it: its file, its copies and every field."""
    record = detail.stored.record
    currency = currency_of(record)
    item = detail.row.summary
    return ContractDetailView(
        id=item.id,
        number_text=_or_none(catalog, item.number),
        title_text=_or_none(catalog, item.title),
        file_name=detail.path.name,
        path=str(detail.path),
        source_key=_SOURCE_KEYS[record.source],
        copies=tuple(str(copy.path) for copy in detail.copies),
        fields=tuple(field_view(field, currency, catalog) for field in record.fields),
    )
