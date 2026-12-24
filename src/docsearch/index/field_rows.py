"""Row <-> domain mapping and list columns for the field tables (migration 0013, M15-T06).

Values are stored as text with a kind (``text``, ``date`` or ``decimal``): dates as ISO text and
amounts as ``str(Decimal)``, read back exactly, never through float. The list columns come
from the effective values of a record (answers already applied by the caller): text, the
signing and end dates, the value in minor units, whether the value is settled, and how many
fields still need checking. Nothing here touches the database.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from docsearch.domain.document_fields import (
    DocumentRecord,
    FieldLevel,
    FieldState,
    FieldValue,
    ReadField,
    TextSpan,
)
from docsearch.domain.document_lists import MAX_ABS_AMOUNT, ListFields
from docsearch.domain.preview import Highlight
from docsearch.index.invoice_rows import strip_tax_code, to_minor

_CENT = Decimal("0.01")

# Columns read back for one stored field, in the order ``read_from_row`` expects.
FIELD_COLUMNS: tuple[str, ...] = (
    "name",
    "position",
    "raw",
    "value_kind",
    "value",
    "page",
    "level",
    "reasons",
    "span_start",
    "span_end",
    "box_x0",
    "box_y0",
    "box_x1",
    "box_y1",
)


@dataclass(frozen=True, slots=True)
class ListColumns:
    """The list columns of a record, from its effective values.

    Attributes:
        value_minor: The value in minor units; None without a value, or when minor units cannot
            hold it exactly.
        value_settled: True when the amount and its currency are both settled (sure, confirmed
            or corrected) and the amount has minor units, so it may enter a total.
        check_count: Fields read at level ``check`` that nobody has answered.
    """

    title: str | None
    number: str | None
    main_date: date | None
    end_date: date | None
    currency: str | None
    value: Decimal | None
    value_minor: int | None
    value_settled: bool
    check_count: int


@dataclass(frozen=True, slots=True)
class PartyRow:
    """One party of a record: folded name and tax code, both may be missing."""

    position: int
    name_key: str | None
    tax_key: str | None


def value_kind(value: FieldValue) -> str:
    """The stored kind of a value: ``text``, ``decimal`` or ``date``."""
    if isinstance(value, str):
        return "text"
    if isinstance(value, Decimal):
        return "decimal"
    return "date"


def value_to_text(value: FieldValue) -> str:
    """The stored text of a value: as written for text and decimals, ISO for dates."""
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def value_from_row(kind: str, text: str) -> FieldValue:
    """Inverse of :func:`value_to_text` for the stored ``kind``."""
    if kind == "text":
        return text
    if kind == "decimal":
        return Decimal(text)
    if kind == "date":
        return date.fromisoformat(text)
    raise ValueError("unknown value kind")


def to_minor_checked(amount: Decimal) -> int:
    """Minor units of an amount, refusing what minor units cannot hold exactly.

    Sums of minor units are exact only when every amount has at most two decimal places, and
    the column is a 64-bit integer, so larger amounts are refused.
    """
    if abs(amount) >= MAX_ABS_AMOUNT:
        raise ValueError("amount is out of range")
    if amount != amount.quantize(_CENT):
        raise ValueError("amount has more than two decimal places")
    return to_minor(amount)


def minor_of(amount: Decimal | None) -> int | None:
    """Minor units of a read amount, or None when they cannot hold it: the record is kept."""
    if amount is None:
        return None
    try:
        return to_minor_checked(amount)
    except ValueError:
        return None


def is_settled_field(record: DocumentRecord, name: str) -> bool:
    """True when the field called ``name`` (index 0) exists and is settled."""
    field = record.get(name)
    return field is not None and field.is_settled


def field_params(record_id: int, read: ReadField) -> tuple[object, ...]:
    """Parameters of one ``document_fields`` insert, in ``FIELD_COLUMNS`` order after the id."""
    span = read.span
    box = read.box
    box_cells: tuple[float | None, ...] = (None, None, None, None)
    if box is not None:
        box_cells = (box.x0, box.y0, box.x1, box.y1)
    return (
        record_id,
        read.name,
        read.index,
        read.raw,
        value_kind(read.value),
        value_to_text(read.value),
        read.page,
        read.level.value,
        json.dumps(list(read.reasons), ensure_ascii=False, separators=(",", ":")),
        None if span is None else span.start,
        None if span is None else span.end,
        *box_cells,
    )


def read_from_row(row: tuple[object, ...]) -> ReadField:
    """The read field of one ``document_fields`` row (columns as in ``FIELD_COLUMNS``)."""
    span = None if row[8] is None else TextSpan(int(str(row[8])), int(str(row[9])))
    box = None
    if row[10] is not None:
        box = Highlight(
            float(str(row[10])), float(str(row[11])), float(str(row[12])), float(str(row[13]))
        )
    reasons_list: list[str] = json.loads(str(row[7]))
    return ReadField(
        name=str(row[0]),
        index=int(str(row[1])),
        raw=str(row[2]),
        value=value_from_row(str(row[3]), str(row[4])),
        page=int(str(row[5])),
        level=FieldLevel(str(row[6])),
        span=span,
        box=box,
        reasons=tuple(reasons_list),
    )


def _text_of(value: FieldValue | None, name: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"field {name} must be text")
    return value


def _day_of(value: FieldValue | None, name: str | None) -> date | None:
    if value is None:
        return None
    if not isinstance(value, date):
        raise ValueError(f"field {name} must be a date")
    return value


def _amount_of(value: FieldValue | None, name: str) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, Decimal):
        raise ValueError(f"field {name} must be an amount")
    return value


def _currency_of(value: FieldValue | None, name: str) -> str | None:
    text = _text_of(value, name)
    if text is None or not text.strip():
        return None
    return text.strip().upper()


def effective_of(record: DocumentRecord, name: str | None) -> FieldValue | None:
    """The effective value of the first field called ``name``; None when missing or rejected."""
    if name is None:
        return None
    field = record.get(name)
    return None if field is None else field.effective


def _check_count(record: DocumentRecord) -> int:
    return sum(
        1
        for item in record.fields
        if item.state is FieldState.READ and item.read.level is FieldLevel.CHECK
    )


def columns_of(record: DocumentRecord, fields: ListFields | None) -> ListColumns:
    """The list columns of ``record``; every column is empty when the type has no entry."""
    check_count = _check_count(record)
    if fields is None:
        return ListColumns(None, None, None, None, None, None, None, False, check_count)
    amount = _amount_of(effective_of(record, fields.value), fields.value)
    minor = minor_of(amount)
    currency = _currency_of(effective_of(record, fields.currency), fields.currency)
    settled = (
        minor is not None
        and currency is not None
        and is_settled_field(record, fields.value)
        and is_settled_field(record, fields.currency)
    )
    return ListColumns(
        title=_text_of(effective_of(record, fields.title), fields.title),
        number=_text_of(effective_of(record, fields.number), fields.number),
        main_date=_day_of(effective_of(record, fields.main_date), fields.main_date),
        end_date=_day_of(effective_of(record, fields.end_date), fields.end_date),
        currency=currency,
        value=amount,
        value_minor=minor,
        value_settled=settled,
        check_count=check_count,
    )


def party_rows(
    record: DocumentRecord, fields: ListFields | None, fold: Callable[[str], str]
) -> tuple[PartyRow, ...]:
    """One row per party position with a name or a tax code, in position order."""
    if fields is None or fields.party_name is None or fields.party_tax_code is None:
        return ()
    name_field, tax_field = fields.party_name, fields.party_tax_code
    rows: list[PartyRow] = []
    for position in _party_positions(record, name_field, tax_field):
        name = _text_of(_party_value(record, name_field, position), name_field)
        code = _text_of(_party_value(record, tax_field, position), tax_field)
        name_key = None if name is None or not name.strip() else fold(name.strip())
        tax_key = strip_tax_code(code)
        if name_key is not None or tax_key is not None:
            rows.append(PartyRow(position, name_key, tax_key))
    return tuple(rows)


def _party_positions(record: DocumentRecord, name: str, tax: str) -> tuple[int, ...]:
    found: set[int] = set()
    for field_name in (name, tax):
        found.update(item.read.index for item in record.all_of(field_name))
    return tuple(sorted(found))


def _party_value(record: DocumentRecord, name: str, position: int) -> FieldValue | None:
    field = record.get(name, position)
    return None if field is None else field.effective
