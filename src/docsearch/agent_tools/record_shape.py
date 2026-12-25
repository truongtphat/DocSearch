"""Value and field shaping shared by the list tools (M15-T15).

The text of a value is the one the CLI prints: ISO for a day, the exact decimal for an amount
(never an exponent), the text as it is. ``field_row`` has the keys of the CLI's contract field
(``contracts_print.field_dict``). Every key here holds document text or a value read from one,
so none of them may appear in a details row; the details keys are checked in ``shaping.py``.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from docsearch.domain.document_fields import DocumentField, FieldValue


def iso_text(day: date | None) -> str | None:
    """The ISO text of a day (``YYYY-MM-DD``); None stays None."""
    return None if day is None else day.isoformat()


def amount_text(value: Decimal | None) -> str | None:
    """The exact decimal as plain text (never an exponent); None stays None."""
    return None if value is None else f"{value:f}"


def value_text(value: FieldValue | None) -> str | None:
    """A field value as text: ISO for a date, exact decimal for an amount, the text as is."""
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return amount_text(value)
    return value


def field_row(field: DocumentField) -> dict[str, object]:
    """One field of a PDF or scan record: its value, what was read, the page and the answer."""
    read = field.read
    return {
        "name": read.name,
        "index": read.index,
        "value": value_text(field.effective),
        "read_value": value_text(read.value),
        "as_written": read.raw,
        "page": read.page,
        "level": read.level.value,
        "state": field.state.value,
    }
