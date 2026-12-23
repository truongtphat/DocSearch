"""Column lists and parameter tuples of ``document_records`` and ``document_parties`` (M15-T22).

Moved out of ``field_repository`` to keep that module small. The list columns hold the effective
values of a record plus its copy key (migration 0014); the order of ``LIST_COLUMNS`` and of
``list_params`` is the same. Nothing here touches the database.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from docsearch.index.field_rows import ListColumns, PartyRow

LIST_COLUMNS = (
    "title, number, main_date, end_date, currency, value, value_minor, value_settled, "
    "check_count, copy_key"
)
LIST_COLUMN_COUNT = 10
UPDATE_LIST = (
    "title = ?, number = ?, main_date = ?, end_date = ?, currency = ?, value = ?, "
    "value_minor = ?, value_settled = ?, check_count = ?, copy_key = ?"
)


def list_params(columns: ListColumns, copy_key: str | None) -> tuple[object, ...]:
    """The list column values in the order of ``LIST_COLUMNS``."""
    return (
        columns.title,
        columns.number,
        _day_text(columns.main_date),
        _day_text(columns.end_date),
        columns.currency,
        None if columns.value is None else str(columns.value),
        columns.value_minor,
        1 if columns.value_settled else 0,
        columns.check_count,
        copy_key,
    )


def party_params(record_id: int, parties: Sequence[PartyRow]) -> list[tuple[object, ...]]:
    """One ``document_parties`` row per party, for the insert of ``record_id``."""
    return [(record_id, item.position, item.name_key, item.tax_key) for item in parties]


def _day_text(day: date | None) -> str | None:
    return None if day is None else day.isoformat()
