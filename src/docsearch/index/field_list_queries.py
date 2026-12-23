"""Queries behind the document lists (migration 0013, M15-T06): one page, the count, the totals.

Criteria come in as domain values and go out in SQL form (folded party name, tax code key,
minor units, upper-case currency). The statements are built in ``field_filters``; this module
runs them and maps the rows. The page gets each row's copy count (M15-T22) from ``copy_queries``
for the rows of the page only. Totals are counted per contract in ``copy_queries``, streamed
group by group: exact, and without an SQL integer SUM that could overflow. Nothing here logs.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from docsearch.domain.document_fields import DocumentType
from docsearch.domain.document_lists import (
    DocumentCriteria,
    DocumentSummary,
    DocumentTotals,
    ListSort,
)
from docsearch.index.copy_queries import COPY_COUNT, group_totals
from docsearch.index.field_filters import FieldCriteria, order_clause, where_clause
from docsearch.index.field_rows import to_minor_checked
from docsearch.index.invoice_rows import strip_tax_code

# The page is chosen first (inner query, sorted and limited); the copy count is computed for the
# rows of that page only, then the page is sorted again in the same order.
_PAGE_SQL = (
    "SELECT r.id, r.file_id, r.doc_type, r.title, r.number, r.main_date, r.end_date, "
    f"r.currency, r.value, r.value_settled, r.check_count, {COPY_COUNT} AS copies "
    "FROM (SELECT * FROM document_records r WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?) r "
    "ORDER BY {order}"
)


def sql_criteria(criteria: DocumentCriteria, fold: Callable[[str], str]) -> FieldCriteria:
    """Criteria in SQL form: folded party, tax key, upper-case currency, minor amounts."""
    return FieldCriteria(
        doc_type=criteria.doc_type.value,
        party_key=_folded(criteria.party, fold),
        tax_key=strip_tax_code(criteria.tax_code),
        date_from=criteria.date_from,
        date_to=criteria.date_to,
        end_from=criteria.end_from,
        end_to=criteria.end_to,
        value_min=_minor_or_none(criteria.value_min),
        value_max=_minor_or_none(criteria.value_max),
        currency=_currency_or_none(criteria.currency),
        needs_checking=criteria.needs_checking,
    )


def summaries(
    conn: sqlite3.Connection, criteria: FieldCriteria, sort: ListSort, limit: int, offset: int
) -> tuple[DocumentSummary, ...]:
    """One page of rows, sorted by ``sort`` (NULLs last, id breaks ties)."""
    where, params = where_clause(criteria)
    sql = _PAGE_SQL.format(where=where, order=order_clause(sort))
    rows = conn.execute(sql, [*params, limit, offset]).fetchall()
    return tuple(_summary_from_row(tuple(row)) for row in rows)


def count(conn: sqlite3.Connection, criteria: FieldCriteria) -> int:
    """How many records match ``criteria``."""
    where, params = where_clause(criteria)
    row = conn.execute(f"SELECT COUNT(*) FROM document_records r WHERE {where}", params).fetchone()
    return 0 if row is None else int(str(row[0]))


def totals(conn: sqlite3.Connection, criteria: FieldCriteria) -> tuple[DocumentTotals, ...]:
    """Per currency: settled count and exact sum, and how many values wait to be checked."""
    where, params = where_clause(criteria)
    return group_totals(conn, where, params)


def _folded(text: str | None, fold: Callable[[str], str]) -> str | None:
    if text is None or not text.strip():
        return None
    return fold(text.strip())


def _currency_or_none(code: str | None) -> str | None:
    if code is None or not code.strip():
        return None
    return code.strip().upper()


def _minor_or_none(amount: Decimal | None) -> int | None:
    return None if amount is None else to_minor_checked(amount)


def _day_of(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))


def _amount_of(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _summary_from_row(row: tuple[object, ...]) -> DocumentSummary:
    return DocumentSummary(
        id=int(str(row[0])),
        file_id=int(str(row[1])),
        doc_type=DocumentType(str(row[2])),
        title=None if row[3] is None else str(row[3]),
        number=None if row[4] is None else str(row[4]),
        main_date=_day_of(row[5]),
        end_date=_day_of(row[6]),
        currency=None if row[7] is None else str(row[7]),
        value=_amount_of(row[8]),
        value_settled=int(str(row[9])) == 1,
        check_count=int(str(row[10])),
        copies=int(str(row[11])),
    )
