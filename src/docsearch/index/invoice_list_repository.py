"""SQL access of the combined invoice list (M15-T28): one page, the count and the totals.

The statements are built in ``invoice_list_queries`` and the totals are summed in
``invoice_list_totals``; this class runs them on one connection and maps the rows. Filters come
in as domain values and leave as SQL values (names folded with the party fold, tax code key,
minor units). Writes are never made here. Nothing here logs: invoice text is private.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import groupby
from pathlib import Path

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import (
    InvoiceListTotalsReport,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.index.invoice_filters import InvoiceCriteria, invoice_criteria
from docsearch.index.invoice_list_queries import (
    Plan,
    page_query,
    pdf_members_query,
    plan_of,
    without_currency_query,
    xml_totals_query,
)
from docsearch.index.invoice_list_totals import ListTally, Member
from docsearch.index.invoice_record_queries import (
    COVER_OF_FILE_QUERY,
    COVER_QUERY,
    file_paths_query,
    record_row_query,
)
from docsearch.index.record_flags import RecordFlagRepository

_SOURCE_OF_RANK: tuple[InvoiceSource, ...] = (
    InvoiceSource.XML,
    InvoiceSource.PDF,
    InvoiceSource.SCAN,
)
_FLAG_CODES_SQL = (
    "SELECT invoice_id, code FROM invoice_flags WHERE invoice_id IN ({marks}) "
    "ORDER BY invoice_id, position"
)


@dataclass(frozen=True, slots=True)
class ListFilters:
    """The M13 invoice filters, as the service passes them (domain values, not SQL form)."""

    seller: str | None = None
    buyer: str | None = None
    tax_code: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    total_min: Decimal | None = None
    total_max: Decimal | None = None
    currency: str | None = None
    flagged_only: bool = False


def _opt_text(value: object) -> str | None:
    return None if value is None else str(value)


def _opt_int(value: object) -> int | None:
    return None if value is None else int(str(value))


def _opt_dec(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _opt_day(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))


def _row_of(
    values: Sequence[object],
    xml_codes: dict[int, tuple[str, ...]],
    record_codes: dict[int, tuple[str, ...]],
) -> InvoiceRow:
    """One row from ``invoice_list_queries.page_query`` columns (src, rid, fid, ..., copies)."""
    source = _SOURCE_OF_RANK[int(str(values[0]))]
    rid = int(str(values[1]))
    return InvoiceRow(
        source=source,
        id=rid,
        file_id=int(str(values[2])),
        form=_opt_text(values[3]),
        serial=_opt_text(values[4]),
        number=_opt_text(values[5]),
        issue_date=_opt_day(values[6]),
        seller_name=_opt_text(values[7]),
        seller_tax_code=_opt_text(values[8]),
        buyer_name=_opt_text(values[9]),
        buyer_tax_code=_opt_text(values[10]),
        currency=_opt_text(values[11]),
        subtotal=_opt_dec(values[12]),
        vat_total=_opt_dec(values[13]),
        total=_opt_dec(values[14]),
        settled=int(str(values[15])) == 1,
        check_count=int(str(values[16])),
        copies=int(str(values[18])),
        flag_codes=(xml_codes if source is InvoiceSource.XML else record_codes).get(rid, ()),
        pdf_file_id=_opt_int(values[17]),
    )


def _member_of(row: Sequence[object]) -> Member:
    return (
        str(row[0]),
        int(str(row[1])) == 1,
        _opt_int(row[2]),
        _opt_int(row[3]),
        _opt_int(row[4]),
    )


class InvoiceListRepository:
    """The combined list on one connection. ``fold`` gives the search form of party names."""

    def __init__(self, conn: sqlite3.Connection, fold: Callable[[str], str]) -> None:
        self._conn = conn
        self._fold = fold
        self._records = RecordFlagRepository(conn)

    def page(
        self,
        filters: ListFilters,
        *,
        sources: frozenset[InvoiceSource],
        needs_checking: bool,
        sort: InvoiceSort,
        limit: int,
        offset: int,
    ) -> tuple[int, tuple[InvoiceRow, ...]]:
        """How many rows match, and one page of them in the sort order, from one statement.

        Flag codes and copies are read for the rows of the page only.
        """
        if limit < 1 or offset < 0:
            raise ValueError("limit must be at least 1 and offset must not be negative")
        plan = self._plan(filters, sources, needs_checking)
        if plan.empty:
            return 0, ()
        sql, params = page_query(plan, sort, limit, offset)
        rows = [tuple(row) for row in self._conn.execute(sql, params).fetchall()]
        total = int(str(rows[0][0])) if rows else 0
        # Each row starts with the count; a row without a source is the empty page.
        found = [row[1:] for row in rows if row[1] is not None]
        xml_ids = [int(str(row[1])) for row in found if int(str(row[0])) == 0]
        record_ids = [int(str(row[1])) for row in found if int(str(row[0])) != 0]
        xml_codes = self._flag_codes(xml_ids)
        record_codes = self._records.codes_of(record_ids)
        return total, tuple(_row_of(row, xml_codes, record_codes) for row in found)

    def record_row(self, record_id: int) -> InvoiceRow | None:
        """The list row of one PDF or scan record, hidden or not; None when it does not exist."""
        row = self._conn.execute(record_row_query(), (record_id,)).fetchone()
        if row is None:
            return None
        codes = self._records.codes_of([record_id])
        return _row_of(tuple(row), {}, codes)

    def covering_invoice(self, record_id: int) -> int | None:
        """The XML invoice that hides the PDF record (D-119), or None when none does."""
        row = self._conn.execute(COVER_QUERY, (record_id,)).fetchone()
        return None if row is None else int(str(row[0]))

    def covering_file_invoice(self, file_id: int) -> int | None:
        """The XML invoice linked to this file, or to a file with the same content; None if none."""
        row = self._conn.execute(COVER_OF_FILE_QUERY, (file_id, file_id)).fetchone()
        return None if row is None else int(str(row[0]))

    def file_paths(self, file_ids: Iterable[int]) -> dict[int, Path]:
        """The paths of the given files in one statement; a missing file is absent."""
        ids = sorted(set(file_ids))
        if not ids:
            return {}
        rows = self._conn.execute(file_paths_query(len(ids)), ids).fetchall()
        return {int(str(row[0])): Path(str(row[1])) for row in rows}

    def totals(
        self, filters: ListFilters, *, sources: frozenset[InvoiceSource], needs_checking: bool
    ) -> InvoiceListTotalsReport:
        """Per currency: the XML sums, and the PDF and scan groups streamed one by one."""
        plan = self._plan(filters, sources, needs_checking)
        tally = ListTally()
        if plan.xml:
            sql, params = xml_totals_query(plan)
            for row in self._conn.execute(sql, params).fetchall():
                tally.add_xml(
                    str(row[0]),
                    int(str(row[1])),
                    _opt_int(row[2]),
                    _opt_int(row[3]),
                    _opt_int(row[4]),
                )
        without = 0
        if plan.pdf_sources:
            without = self._add_pdf_groups(plan, tally)
        return tally.report(without)

    def _add_pdf_groups(self, plan: Plan, tally: ListTally) -> int:
        """Stream the PDF and scan groups into ``tally``; returns the records without currency."""
        sql, params = pdf_members_query(plan)
        cursor = self._conn.execute(sql, params)
        for _group, rows in groupby(cursor, key=lambda row: str(row[5])):
            tally.add_group([_member_of(row) for row in rows])
        sql, params = without_currency_query(plan)
        row = self._conn.execute(sql, params).fetchone()
        return 0 if row is None else int(str(row[0]))

    def _plan(
        self,
        filters: ListFilters,
        sources: frozenset[InvoiceSource],
        needs_checking: bool,
    ) -> Plan:
        criteria: InvoiceCriteria = invoice_criteria(
            self._fold,
            seller=filters.seller,
            buyer=filters.buyer,
            tax_code=filters.tax_code,
            date_from=filters.date_from,
            date_to=filters.date_to,
            total_min=filters.total_min,
            total_max=filters.total_max,
            currency=filters.currency,
            flagged_only=filters.flagged_only,
        )
        return plan_of(criteria, sources, needs_checking)

    def _flag_codes(self, invoice_ids: Sequence[int]) -> dict[int, tuple[str, ...]]:
        """Flag codes of the given XML invoices in one query, in check order."""
        if not invoice_ids:
            return {}
        marks = ", ".join("?" for _ in invoice_ids)
        rows = self._conn.execute(_FLAG_CODES_SQL.format(marks=marks), list(invoice_ids)).fetchall()
        grouped: dict[int, list[str]] = {}
        for row in rows:
            grouped.setdefault(int(str(row[0])), []).append(str(row[1]))
        return {key: tuple(codes) for key, codes in grouped.items()}
