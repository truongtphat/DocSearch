"""Plain values the contracts view shows (M15-T11): one list row, totals, a contract in full.

Each builder turns one domain value into strings the view can show as they are. Amounts are money
text, the same as the invoices view; no value is computed or summed here. A missing text or amount
is the word of ``contracts.none``. The reading order of the fields is the record's own order, which
is the order the ``contracts show`` command uses.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import MappingProxyType
from typing import Final

from docsearch.domain.contract_query import ContractDetail, ContractRow
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    FieldState,
    FieldValue,
    RecordSource,
)
from docsearch.domain.document_lists import CURRENCY, REPEATED_FIELDS, DocumentTotals
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_text import amount_text
from docsearch.text.amounts import format_amount

NONE_KEY: Final = "contracts.none"
_SOURCE_KEYS: Final[MappingProxyType[RecordSource, str]] = MappingProxyType(
    {
        RecordSource.TEXT: "contracts.source_text",
        RecordSource.SCAN: "contracts.source_scan",
        RecordSource.WORD: "contracts.source_word",
    }
)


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
class FieldView:
    """One read field with the person's answer, ready for the view.

    Attributes:
        key: ``(name, index)``, the identity of the field inside the contract.
        label_key: Catalog key of the field's name.
        party: 1-based party number for a repeated field, else None.
        value: The value in use, as text.
        read_value: The value as read, only when a person changed or rejected it; else None.
        as_written: The passage as written in the document.
        page: 1-based page of the passage.
        state_key: One catalog key for the state and level: sure, check, confirmed, corrected,
            rejected.
        reason_keys: Catalog keys of the reasons for the level.
        can_confirm, can_reject, can_undo: Which answers may be given now.
    """

    key: tuple[str, int]
    label_key: str
    party: int | None
    value: str
    read_value: str | None
    as_written: str
    page: int
    state_key: str
    reason_keys: tuple[str, ...]
    can_confirm: bool
    can_reject: bool
    can_undo: bool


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


def _money(catalog: Catalog, value: Decimal | None, currency: str | None) -> str:
    """An amount with its currency; without a currency, the plain decimal."""
    if value is not None and currency is None:
        return f"{value:f}"
    return amount_text(catalog, value, currency or "", none_key=NONE_KEY)


def row_of(row: ContractRow, catalog: Catalog) -> ContractRowView:
    """The list row of one contract."""
    item = row.summary
    return ContractRowView(
        id=item.id,
        number_text=_or_none(catalog, item.number),
        date_text=_iso_or_none(catalog, item.main_date),
        parties=row.parties,
        value_text=_money(catalog, item.value, item.currency),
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


def _value_text(catalog: Catalog, value: FieldValue | None, currency: str | None) -> str:
    if value is None:
        return catalog.t(NONE_KEY)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return _money(catalog, value, currency)
    return value


def _state_key(field: DocumentField) -> str:
    """Sure or check while nobody answered; otherwise the state of the answer."""
    if field.state is FieldState.READ:
        return f"contracts.state_{field.read.level.value}"
    return f"contracts.state_{field.state.value}"


def field_view(field: DocumentField, currency: str | None, catalog: Catalog) -> FieldView:
    """One read field with its answer, as the view shows it."""
    read = field.read
    changed = field.state in (FieldState.CORRECTED, FieldState.REJECTED)
    return FieldView(
        key=read.key,
        label_key=f"contracts.field_{read.name}",
        party=read.index + 1 if read.name in REPEATED_FIELDS else None,
        value=_value_text(catalog, field.effective, currency),
        read_value=_value_text(catalog, read.value, currency) if changed else None,
        as_written=read.raw,
        page=read.page,
        state_key=_state_key(field),
        reason_keys=tuple(f"contracts.reason_{code}" for code in read.reasons),
        can_confirm=field.state is not FieldState.CONFIRMED,
        can_reject=field.state is not FieldState.REJECTED,
        can_undo=field.answer is not None,
    )


def currency_of(record: DocumentRecord) -> str | None:
    """The effective currency of the record, or None when there is none."""
    field = record.get(CURRENCY)
    if field is None or not isinstance(field.effective, str):
        return None
    return field.effective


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
