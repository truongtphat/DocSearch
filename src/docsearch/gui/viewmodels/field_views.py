"""One read field with the person's answer, as the view shows it (M15-T11, shared by M15-T34).

The contracts and the invoices read their fields with the same answers, so the value text, the
state and the reasons are built here. The name of a field has a catalog key with a prefix: the
contracts use ``contracts.field_*``, the invoices ``invoices.read_*`` (their ``field_*`` keys are
taken by the XML detail). The state and reason texts are ``contracts.*`` for both. A missing value
is the word of ``contracts.none``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    FieldState,
    FieldValue,
)
from docsearch.domain.document_lists import CURRENCY, REPEATED_FIELDS
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_text import amount_text

NONE_KEY: Final = "contracts.none"
DEFAULT_LABEL_PREFIX: Final = "contracts.field_"

__all__ = [
    "DEFAULT_LABEL_PREFIX",
    "NONE_KEY",
    "FieldView",
    "currency_of",
    "field_view",
    "money_text",
]


@dataclass(frozen=True, slots=True)
class FieldView:
    """One read field with the person's answer, ready for the view.

    Attributes:
        key: ``(name, index)``, the identity of the field inside the contract or the record.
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


def _value_text(catalog: Catalog, value: FieldValue | None, currency: str | None) -> str:
    if value is None:
        return catalog.t(NONE_KEY)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return money_text(catalog, value, currency)
    return value


def money_text(catalog: Catalog, value: Decimal | None, currency: str | None) -> str:
    """An amount with its currency; without a currency, the plain decimal."""
    if value is not None and currency is None:
        return f"{value:f}"
    return amount_text(catalog, value, currency or "", none_key=NONE_KEY)


def _state_key(field: DocumentField) -> str:
    """Sure or check while nobody answered; otherwise the state of the answer."""
    if field.state is FieldState.READ:
        return f"contracts.state_{field.read.level.value}"
    return f"contracts.state_{field.state.value}"


def field_view(
    field: DocumentField,
    currency: str | None,
    catalog: Catalog,
    *,
    label_prefix: str = DEFAULT_LABEL_PREFIX,
) -> FieldView:
    """One read field with its answer, as the view shows it.

    ``label_prefix`` is the catalog prefix of the field's name (``contracts.field_`` by default).
    """
    read = field.read
    changed = field.state in (FieldState.CORRECTED, FieldState.REJECTED)
    return FieldView(
        key=read.key,
        label_key=f"{label_prefix}{read.name}",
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
