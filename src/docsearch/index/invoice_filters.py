"""WHERE clause, sort order and totals SQL for invoice lists (M13-T05).

One builder serves ``list_page``, ``count`` and ``totals``. Values only ever travel as
parameters; the SQL text is built from fixed fragments. Names given here are already in
search form: party keys are folded and tax codes are given as their spaces-removed key.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from docsearch.domain.invoice import InvoiceSort

_ALWAYS_TRUE = "1 = 1"
_LIKE_ESCAPE_CHARS = str.maketrans({"\\": "\\\\", "%": "\\%", "_": "\\_"})

_ORDER: dict[InvoiceSort, str] = {
    InvoiceSort.DATE_DESC: "i.issue_date DESC, i.id DESC",
    InvoiceSort.DATE_ASC: "i.issue_date ASC, i.id ASC",
    InvoiceSort.TOTAL_DESC: "i.total_minor DESC, i.id DESC",
    InvoiceSort.TOTAL_ASC: "i.total_minor ASC, i.id ASC",
    InvoiceSort.SELLER_ASC: "i.seller_key ASC, i.id ASC",
}


@dataclass(frozen=True, slots=True)
class InvoiceCriteria:
    """Filters in SQL form. Every field is optional; ``flagged_only`` is off by default.

    Attributes:
        seller_key: Folded seller name; substring match.
        buyer_key: Folded buyer name; substring match.
        tax_code: Tax code key (spaces removed); matches the seller or the buyer key.
        date_from: First issue date, inclusive.
        date_to: Last issue date, inclusive.
        total_min: Lowest total in minor units, inclusive.
        total_max: Highest total in minor units, inclusive.
        currency: Currency code.
        flagged_only: Only invoices with at least one failed check.
    """

    seller_key: str | None = None
    buyer_key: str | None = None
    tax_code: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    total_min: int | None = None
    total_max: int | None = None
    currency: str | None = None
    flagged_only: bool = False


def like_contains(text: str) -> str:
    """A ``LIKE`` pattern matching ``text`` anywhere; ``%``, ``_`` and ``\\`` match literally."""
    return "%" + text.translate(_LIKE_ESCAPE_CHARS) + "%"


def where_clause(criteria: InvoiceCriteria) -> tuple[str, list[object]]:
    """The ``WHERE`` condition (without the keyword) and its parameters, in order."""
    parts: list[str] = []
    params: list[object] = []
    if criteria.seller_key is not None:
        parts.append("i.seller_key LIKE ? ESCAPE '\\'")
        params.append(like_contains(criteria.seller_key))
    if criteria.buyer_key is not None:
        parts.append("i.buyer_key LIKE ? ESCAPE '\\'")
        params.append(like_contains(criteria.buyer_key))
    if criteria.tax_code is not None:
        parts.append("(i.seller_tax_key = ? OR i.buyer_tax_key = ?)")
        params.extend((criteria.tax_code, criteria.tax_code))
    if criteria.date_from is not None:
        parts.append("i.issue_date >= ?")
        params.append(criteria.date_from.isoformat())
    if criteria.date_to is not None:
        parts.append("i.issue_date <= ?")
        params.append(criteria.date_to.isoformat())
    if criteria.total_min is not None:
        parts.append("i.total_minor >= ?")
        params.append(criteria.total_min)
    if criteria.total_max is not None:
        parts.append("i.total_minor <= ?")
        params.append(criteria.total_max)
    if criteria.currency is not None:
        parts.append("i.currency = ?")
        params.append(criteria.currency)
    if criteria.flagged_only:
        parts.append("i.flag_count > 0")
    if not parts:
        return _ALWAYS_TRUE, params
    return " AND ".join(parts), params


def order_clause(sort: InvoiceSort) -> str:
    """The ``ORDER BY`` terms for ``sort``; the invoice id always breaks ties."""
    return _ORDER[sort]
