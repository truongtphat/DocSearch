"""WHERE clause, sort order and totals SQL for document lists (migration 0013, M15-T06).

One builder serves ``list_page``, ``count`` and ``totals``. Values only ever travel as
parameters; the SQL text is built from fixed fragments. Names given here are already in search
form: the party name is folded, the tax code is a spaces-removed key, the currency is upper
case and the amounts are minor units.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from docsearch.domain.document_lists import ListSort
from docsearch.index.invoice_filters import like_contains

_ORDER: dict[ListSort, str] = {
    ListSort.DATE_DESC: "r.main_date DESC, r.id DESC",
    ListSort.DATE_ASC: "(r.main_date IS NULL), r.main_date, r.id",
    ListSort.VALUE_DESC: "r.value_minor DESC, r.id DESC",
    ListSort.VALUE_ASC: "(r.value_minor IS NULL), r.value_minor, r.id",
    ListSort.END_ASC: "(r.end_date IS NULL), r.end_date, r.id",
}

_TOTALS_ROWS = (
    "SELECT r.currency, r.value_settled, r.value_minor FROM document_records r "
    "WHERE {where} AND r.currency IS NOT NULL AND r.value IS NOT NULL"
)


@dataclass(frozen=True, slots=True)
class FieldCriteria:
    """Filters in SQL form. ``doc_type`` is always given: every list is one type.

    Attributes:
        doc_type: Stored document type.
        party_key: Folded party name; substring match on the same party as ``tax_key``.
        tax_key: Tax code key (spaces removed).
        date_from, date_to: Main date range, inclusive.
        end_from, end_to: End date range, inclusive.
        value_min, value_max: Value range in minor units, inclusive.
        currency: Currency code.
        needs_checking: Only records with a field still to check.
    """

    doc_type: str
    party_key: str | None = None
    tax_key: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    end_from: date | None = None
    end_to: date | None = None
    value_min: int | None = None
    value_max: int | None = None
    currency: str | None = None
    needs_checking: bool = False


def _party_condition(criteria: FieldCriteria, parts: list[str], params: list[object]) -> None:
    """One ``EXISTS`` over the parties: a name and a tax code must match the same party."""
    conditions: list[str] = []
    values: list[object] = []
    if criteria.party_key is not None:
        conditions.append("p.name_key LIKE ? ESCAPE '\\'")
        values.append(like_contains(criteria.party_key))
    if criteria.tax_key is not None:
        conditions.append("p.tax_key = ?")
        values.append(criteria.tax_key)
    if not conditions:
        return
    parts.append(
        "EXISTS (SELECT 1 FROM document_parties p WHERE p.record_id = r.id AND "
        + " AND ".join(conditions)
        + ")"
    )
    params.extend(values)


def where_clause(criteria: FieldCriteria) -> tuple[str, list[object]]:
    """The ``WHERE`` condition (without the keyword) and its parameters, in order."""
    parts: list[str] = ["r.doc_type = ?"]
    params: list[object] = [criteria.doc_type]
    _party_condition(criteria, parts, params)
    _add_day(parts, params, "r.main_date >= ?", criteria.date_from)
    _add_day(parts, params, "r.main_date <= ?", criteria.date_to)
    _add_day(parts, params, "r.end_date >= ?", criteria.end_from)
    _add_day(parts, params, "r.end_date <= ?", criteria.end_to)
    if criteria.value_min is not None:
        parts.append("r.value_minor >= ?")
        params.append(criteria.value_min)
    if criteria.value_max is not None:
        parts.append("r.value_minor <= ?")
        params.append(criteria.value_max)
    if criteria.currency is not None:
        parts.append("r.currency = ?")
        params.append(criteria.currency)
    if criteria.needs_checking:
        parts.append("r.check_count > 0")
    return " AND ".join(parts), params


def _add_day(parts: list[str], params: list[object], condition: str, day: date | None) -> None:
    if day is not None:
        parts.append(condition)
        params.append(day.isoformat())


def order_clause(sort: ListSort) -> str:
    """The ``ORDER BY`` terms for ``sort``; NULLs last; the record id breaks ties."""
    return _ORDER[sort]


def totals_rows_sql(where: str) -> str:
    """Statement for the totals: one row per record with a currency and a value."""
    return _TOTALS_ROWS.format(where=where)
