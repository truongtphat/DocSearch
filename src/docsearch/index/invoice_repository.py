"""SQL for the invoice tables (migration 0011, M13-T05).

Every statement that touches ``invoices``, ``invoice_lines``, ``invoice_rates`` or
``invoice_flags`` lives in this package. Methods take and return domain values. Writes run on
the open transaction of their connection (:class:`UnitOfWork` opens it) and never commit.
Nothing here logs: invoice text is private.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from docsearch.domain.invoice import (
    CurrencyTotals,
    EInvoice,
    InvoiceFlag,
    InvoiceSort,
    InvoiceSummary,
    PdfLink,
    StoredInvoice,
)
from docsearch.index import invoice_link_queries
from docsearch.index.codec import inserted_row_id
from docsearch.index.db import IndexDatabaseError, TransactionError
from docsearch.index.invoice_filters import InvoiceCriteria, order_clause, where_clause
from docsearch.index.invoice_rows import (
    INVOICE_COLUMNS,
    SUMMARY_COLUMNS,
    flag_params,
    flags_from_rows,
    invoice_from_row,
    invoice_params,
    line_params,
    rate_params,
    stored_from_parts,
    strip_tax_code,
    sum_or_zero,
    summary_from_row,
    to_minor,
)

_INSERT_INVOICE = """
INSERT INTO invoices (
    file_id, form, serial, number, issue_date, signing_date, currency, exchange_rate,
    seller_name, seller_tax_code, seller_tax_key, seller_address, seller_key,
    buyer_name, buyer_tax_code, buyer_tax_key, buyer_address, buyer_person, buyer_key,
    subtotal, vat_total, discount_total, total, subtotal_minor, vat_minor, total_minor,
    total_in_words, tax_authority_code, signature_present, kind, related_invoice, flag_count
) VALUES (
    :file_id, :form, :serial, :number, :issue_date, :signing_date, :currency, :exchange_rate,
    :seller_name, :seller_tax_code, :seller_tax_key, :seller_address, :seller_key,
    :buyer_name, :buyer_tax_code, :buyer_tax_key, :buyer_address, :buyer_person, :buyer_key,
    :subtotal, :vat_total, :discount_total, :total, :subtotal_minor, :vat_minor, :total_minor,
    :total_in_words, :tax_authority_code, :signature_present, :kind, :related_invoice,
    :flag_count
)
"""
_INSERT_LINE = (
    "INSERT INTO invoice_lines (invoice_id, position, number, name, unit, quantity, unit_price, "
    "discount, amount, vat_rate, is_discount_line) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_INSERT_RATE = (
    "INSERT INTO invoice_rates (invoice_id, position, vat_rate, taxable_amount, vat_amount) "
    "VALUES (?, ?, ?, ?, ?)"
)
_INSERT_FLAG = (
    "INSERT INTO invoice_flags (invoice_id, position, code, message_key, values_json) "
    "VALUES (?, ?, ?, ?, ?)"
)
_SELECT_INVOICE = f"SELECT {', '.join(INVOICE_COLUMNS)} FROM invoices WHERE id = ?"
_SELECT_LINES = (
    "SELECT number, name, unit, quantity, unit_price, discount, amount, vat_rate, "
    "is_discount_line FROM invoice_lines WHERE invoice_id = ? ORDER BY position"
)
_SELECT_RATES = (
    "SELECT vat_rate, taxable_amount, vat_amount FROM invoice_rates "
    "WHERE invoice_id = ? ORDER BY position"
)
_SELECT_FLAGS = (
    "SELECT code, message_key, values_json FROM invoice_flags "
    "WHERE invoice_id = ? ORDER BY position"
)
_TOTALS_SQL = (
    "SELECT i.currency, COUNT(*), SUM(i.subtotal_minor), SUM(i.vat_minor), SUM(i.total_minor) "
    "FROM invoices i WHERE {where} GROUP BY i.currency ORDER BY i.currency"
)


class InvoiceRepository:
    """Rows of the invoice tables. ``fold`` gives the search form of party names."""

    def __init__(self, conn: sqlite3.Connection, fold: Callable[[str], str]) -> None:
        self._conn = conn
        self._fold = fold

    def replace_for_file(
        self, file_id: int, invoice: EInvoice, flags: Sequence[InvoiceFlag]
    ) -> int:
        """Delete the file's invoice (cascade) and insert the new one with lines, rates, flags.

        Runs in the caller's transaction: raises :class:`TransactionError` when none is open.
        Returns the invoice id. Tax codes are stored as written, with their spaces-removed keys.
        """
        if not self._conn.in_transaction:
            raise TransactionError("invoice writes need an open transaction")
        self.delete_for_file(file_id)
        try:
            cursor = self._conn.execute(
                _INSERT_INVOICE, invoice_params(invoice, self._fold, file_id, len(flags))
            )
            invoice_id = inserted_row_id(cursor)
            self._conn.executemany(
                _INSERT_LINE,
                [line_params(invoice_id, pos, line) for pos, line in enumerate(invoice.lines)],
            )
            self._conn.executemany(
                _INSERT_RATE,
                [
                    rate_params(invoice_id, pos, rate)
                    for pos, rate in enumerate(invoice.rate_summaries)
                ],
            )
            self._conn.executemany(
                _INSERT_FLAG,
                [flag_params(invoice_id, pos, flag) for pos, flag in enumerate(flags)],
            )
        except sqlite3.Error as exc:
            raise IndexDatabaseError("cannot store the invoice") from exc
        return invoice_id

    def delete_for_file(self, file_id: int) -> bool:
        """Delete the invoice of ``file_id`` with its lines, rates and flags; False if none."""
        cursor = self._conn.execute("DELETE FROM invoices WHERE file_id = ?", (file_id,))
        return cursor.rowcount > 0

    def get(self, invoice_id: int) -> StoredInvoice | None:
        """The stored invoice with this id, or None."""
        row = self._conn.execute(_SELECT_INVOICE, (invoice_id,)).fetchone()
        if row is None:
            return None
        record = dict(zip(INVOICE_COLUMNS, tuple(row), strict=True))
        lines = self._conn.execute(_SELECT_LINES, (invoice_id,)).fetchall()
        rates = self._conn.execute(_SELECT_RATES, (invoice_id,)).fetchall()
        flag_rows = self._conn.execute(_SELECT_FLAGS, (invoice_id,)).fetchall()
        invoice = invoice_from_row(record, [tuple(r) for r in lines], [tuple(r) for r in rates])
        return stored_from_parts(record, invoice, flags_from_rows([tuple(r) for r in flag_rows]))

    def get_by_file(self, file_id: int) -> StoredInvoice | None:
        """The stored invoice of ``file_id``, or None when the file has none."""
        row = self._conn.execute("SELECT id FROM invoices WHERE file_id = ?", (file_id,)).fetchone()
        return None if row is None else self.get(int(row[0]))

    def set_pdf_link(self, invoice_id: int, pdf_file_id: int | None, link: PdfLink) -> None:
        """Store the linked PDF (None for none or several) and how it was found (M13-T07)."""
        invoice_link_queries.set_link(self._conn, invoice_id, pdf_file_id, link)

    def iter_in_folder(self, folder: Path) -> Iterator[tuple[int, int, Path, str, str, str | None]]:
        """Invoices whose XML is directly in ``folder``: (invoice id, file id, path, serial,
        number, seller tax key). Streamed; do not write while iterating."""
        return invoice_link_queries.invoices_in_folder(self._conn, folder)

    def list_page(
        self,
        *,
        seller: str | None = None,
        buyer: str | None = None,
        tax_code: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        total_min: Decimal | None = None,
        total_max: Decimal | None = None,
        currency: str | None = None,
        flagged_only: bool = False,
        sort: InvoiceSort = InvoiceSort.DATE_DESC,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[InvoiceSummary, ...]:
        """One page of invoice rows, sorted by ``sort`` (ties by id), with their flag codes."""
        if limit < 1 or offset < 0:
            raise ValueError("limit must be at least 1 and offset must not be negative")
        criteria = self._criteria(
            seller=seller,
            buyer=buyer,
            tax_code=tax_code,
            date_from=date_from,
            date_to=date_to,
            total_min=total_min,
            total_max=total_max,
            currency=currency,
            flagged_only=flagged_only,
        )
        where, params = where_clause(criteria)
        sql = (
            f"SELECT {SUMMARY_COLUMNS} FROM invoices i WHERE {where} "
            f"ORDER BY {order_clause(sort)} LIMIT ? OFFSET ?"
        )
        rows = [tuple(r) for r in self._conn.execute(sql, [*params, limit, offset]).fetchall()]
        codes = self._flag_codes([int(str(row[0])) for row in rows])
        return tuple(summary_from_row(row, codes.get(int(str(row[0])), ())) for row in rows)

    def count(
        self,
        *,
        seller: str | None = None,
        buyer: str | None = None,
        tax_code: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        total_min: Decimal | None = None,
        total_max: Decimal | None = None,
        currency: str | None = None,
        flagged_only: bool = False,
    ) -> int:
        """How many invoices match the filters."""
        criteria = self._criteria(
            seller=seller,
            buyer=buyer,
            tax_code=tax_code,
            date_from=date_from,
            date_to=date_to,
            total_min=total_min,
            total_max=total_max,
            currency=currency,
            flagged_only=flagged_only,
        )
        where, params = where_clause(criteria)
        row = self._conn.execute(
            f"SELECT COUNT(*) FROM invoices i WHERE {where}", params
        ).fetchone()
        return 0 if row is None else int(row[0])

    def totals(
        self,
        *,
        seller: str | None = None,
        buyer: str | None = None,
        tax_code: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        total_min: Decimal | None = None,
        total_max: Decimal | None = None,
        currency: str | None = None,
        flagged_only: bool = False,
    ) -> tuple[CurrencyTotals, ...]:
        """Count and sums of the matching invoices, one entry per currency (sorted)."""
        criteria = self._criteria(
            seller=seller,
            buyer=buyer,
            tax_code=tax_code,
            date_from=date_from,
            date_to=date_to,
            total_min=total_min,
            total_max=total_max,
            currency=currency,
            flagged_only=flagged_only,
        )
        where, params = where_clause(criteria)
        rows = self._conn.execute(_TOTALS_SQL.format(where=where), params).fetchall()
        return tuple(
            CurrencyTotals(
                currency=str(row[0]),
                count=int(str(row[1])),
                subtotal=sum_or_zero(row[2]),
                vat_total=sum_or_zero(row[3]),
                total=sum_or_zero(row[4]),
            )
            for row in rows
        )

    def _flag_codes(self, invoice_ids: Sequence[int]) -> dict[int, tuple[str, ...]]:
        """Flag codes of many invoices in one query, in check order."""
        if not invoice_ids:
            return {}
        marks = ", ".join("?" for _ in invoice_ids)
        rows = self._conn.execute(
            "SELECT invoice_id, code FROM invoice_flags "
            f"WHERE invoice_id IN ({marks}) ORDER BY invoice_id, position",
            list(invoice_ids),
        ).fetchall()
        grouped: dict[int, list[str]] = {}
        for row in rows:
            grouped.setdefault(int(row[0]), []).append(str(row[1]))
        return {key: tuple(codes) for key, codes in grouped.items()}

    def _criteria(
        self,
        *,
        seller: str | None,
        buyer: str | None,
        tax_code: str | None,
        date_from: date | None,
        date_to: date | None,
        total_min: Decimal | None,
        total_max: Decimal | None,
        currency: str | None,
        flagged_only: bool,
    ) -> InvoiceCriteria:
        """Filters in SQL form: folded names, tax code and currency normalised, minor totals."""
        return InvoiceCriteria(
            seller_key=self._folded(seller),
            buyer_key=self._folded(buyer),
            tax_code=strip_tax_code(tax_code),
            date_from=date_from,
            date_to=date_to,
            total_min=None if total_min is None else to_minor(total_min),
            total_max=None if total_max is None else to_minor(total_max),
            currency=None if currency is None or not currency.strip() else currency.strip().upper(),
            flagged_only=flagged_only,
        )

    def _folded(self, text: str | None) -> str | None:
        """Search form of a name filter; blank filters mean no filter."""
        if text is None or not text.strip():
            return None
        return self._fold(text.strip())
