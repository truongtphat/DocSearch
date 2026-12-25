"""SQL of the combined invoice list (M15-T28): one statement gives the count and a page.

The XML branch reads ``invoices``. The PDF and scan branch reads ``document_records`` joined to
``invoice_records`` (type invoice, source text or scan). ``HIDDEN`` is the one condition that
hides a PDF record an XML invoice already covers; the page, the count and the totals all use it.

The page statement evaluates the PDF records once, as a materialised set ``v``: its count and
its top rows come from that set. Without a filter the XML count is the table count and the XML
top rows come from the sort index; with a filter the matching XML rows are materialised too. Each
branch is cut to ``offset + limit`` rows before the branches are merged. Display columns are read
only for the rows of the page. The count is returned on every statement, also for a page past
the end. Values travel as parameters only. Nothing here logs.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.domain.document_fields import DocumentType
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceSource
from docsearch.index.copy_queries import COPY_COUNT, GROUP_KEY
from docsearch.index.invoice_filters import (
    InvoiceCriteria,
    has_filter,
    like_contains,
    where_clause,
)

# A PDF record is hidden when an XML invoice ``h`` exists with (a) ``h.pdf_file_id`` = its file,
# or (b) the same serial key and number key and either the same seller tax key, or a seller
# tax code that is missing on either side or not settled on the PDF side, with the same total
# (minor units) and issue date,
# or (c) the same content as a PDF that an XML invoice is linked to (the field pass skips linked
# PDFs, so the linked file may have no record of its own; the same file in another folder is
# then hidden too). Removing the link lists the PDF again.
HIDDEN = (
    "NOT EXISTS (SELECT 1 FROM invoices h WHERE h.pdf_file_id = r.file_id) "
    "AND NOT EXISTS (SELECT 1 FROM invoices h WHERE h.serial_key = s.serial_key "
    "AND h.number_key = s.number_key AND (h.seller_tax_key = s.seller_tax_key "
    "OR ((s.seller_tax_key IS NULL OR s.seller_tax_settled = 0 OR h.seller_tax_key IS NULL) "
    "AND h.total_minor = r.value_minor AND h.issue_date = r.main_date))) "
    "AND NOT EXISTS (SELECT 1 FROM files f JOIN invoices h ON h.pdf_file_id = f.id "
    "WHERE f.hash = r.content_hash)"
)
# A PDF record's amounts may enter a total only when its identity and amounts are settled and its
# seller tax code is settled too: a misread code is "to check", never a sum.
SUMMABLE = "(s.settled = 1 AND s.seller_tax_settled = 1)"
# CROSS JOIN keeps ``r`` the outer loop, and the unary ``+`` on ``doc_type`` stops the planner
# from using an index on it: the PDF records are then read in stored order, as the totals and the
# materialised set expect. Both the page and the totals use this order.
PDF_FROM = "document_records r CROSS JOIN invoice_records s ON s.record_id = r.id"
_PDF_SOURCE_TEXT: dict[InvoiceSource, str] = {InvoiceSource.PDF: "text", InvoiceSource.SCAN: "scan"}
PDF_SOURCE_RANK = "CASE WHEN r.source = 'scan' THEN 2 ELSE 1 END"
_SQLITE_MAX_INT = 2**63 - 1
# Display columns of the page, read for the rows of the page only. ``p`` is the page row and
# ``i``, ``r``, ``s`` the joined row of its source (only one of ``i`` and ``r`` is present).
DISPLAY_COLUMNS = (
    "p.src, p.rid, COALESCE(i.file_id, r.file_id), COALESCE(i.form, s.form), "
    "COALESCE(i.serial, s.serial), COALESCE(i.number, r.number), "
    "COALESCE(i.issue_date, r.main_date), COALESCE(i.seller_name, s.seller_name), "
    "COALESCE(i.seller_tax_code, s.seller_tax_code), COALESCE(i.buyer_name, s.buyer_name), "
    "COALESCE(i.buyer_tax_code, s.buyer_tax_code), COALESCE(i.currency, r.currency), "
    "COALESCE(i.subtotal, s.subtotal), COALESCE(i.vat_total, s.vat_total), "
    "COALESCE(i.total, r.value), "
    f"CASE WHEN p.src = 0 OR {SUMMABLE} THEN 1 ELSE 0 END, "
    "CASE WHEN p.src = 0 THEN 0 ELSE r.check_count END, "
    "CASE WHEN p.src = 0 THEN i.pdf_file_id ELSE r.file_id END, "
    "CASE WHEN p.src = 0 THEN 0 ELSE (SELECT "
    f"{COPY_COUNT} FROM document_records r WHERE r.id = p.rid) END, p.k"
)


@dataclass(frozen=True, slots=True)
class _Spec:
    """How one sort reads its key: the expression of each branch, the output alias, direction."""

    xml_key: str
    pdf_key: str
    descending: bool

    @property
    def direction(self) -> str:
        return "DESC" if self.descending else "ASC"

    @property
    def merge_order(self) -> str:
        """ORDER BY of merged rows (alias names): NULLs last, then key, source and id."""
        direction = self.direction
        return f"(k IS NULL), k {direction}, src ASC, rid {direction}"


_SPECS: dict[InvoiceSort, _Spec] = {
    InvoiceSort.DATE_DESC: _Spec("i.issue_date", "r.main_date", True),
    InvoiceSort.DATE_ASC: _Spec("i.issue_date", "r.main_date", False),
    InvoiceSort.TOTAL_DESC: _Spec("i.total_minor", "r.value_minor", True),
    InvoiceSort.TOTAL_ASC: _Spec("i.total_minor", "r.value_minor", False),
    InvoiceSort.SELLER_ASC: _Spec("i.seller_key", "s.seller_key", False),
}


@dataclass(frozen=True, slots=True)
class Plan:
    """Which branches a query reads, and with which filters.

    Attributes:
        xml: Read the XML invoices.
        pdf_sources: The PDF sources read (``text``, ``scan``); empty for no PDF branch.
        criteria: The filters in SQL form; both branches read them with the same meaning.
        needs_checking: Only PDF records with a field to check.
    """

    xml: bool
    pdf_sources: tuple[str, ...]
    criteria: InvoiceCriteria
    needs_checking: bool

    @property
    def empty(self) -> bool:
        """True when no branch is read: every query then gives nothing."""
        return not self.xml and not self.pdf_sources


def plan_of(
    criteria: InvoiceCriteria, sources: frozenset[InvoiceSource], needs_checking: bool
) -> Plan:
    """The branches for ``sources``. ``flagged_only`` keeps both branches (M15-T29);
    ``needs_checking`` leaves the XML rows out, as they have no field to check."""
    pdf_sources = tuple(
        _PDF_SOURCE_TEXT[item]
        for item in InvoiceSource
        if item in sources and item in _PDF_SOURCE_TEXT
    )
    return Plan(
        xml=InvoiceSource.XML in sources and not needs_checking,
        pdf_sources=pdf_sources,
        criteria=criteria,
        needs_checking=needs_checking,
    )


def _pdf_clause(plan: Plan) -> tuple[str, list[object]]:
    """WHERE of the PDF branch: the invoice type, the sources, the filters and HIDDEN."""
    criteria = plan.criteria
    marks = ", ".join("?" for _ in plan.pdf_sources)
    parts = [f"+r.doc_type = '{DocumentType.INVOICE.value}'", f"r.source IN ({marks})"]
    params: list[object] = [*plan.pdf_sources]
    if criteria.seller_key is not None:
        parts.append("s.seller_key LIKE ? ESCAPE '\\'")
        params.append(like_contains(criteria.seller_key))
    if criteria.buyer_key is not None:
        parts.append("s.buyer_key LIKE ? ESCAPE '\\'")
        params.append(like_contains(criteria.buyer_key))
    if criteria.tax_code is not None:
        parts.append("(s.seller_tax_key = ? OR s.buyer_tax_key = ?)")
        params.extend((criteria.tax_code, criteria.tax_code))
    if criteria.date_from is not None:
        parts.append("r.main_date >= ?")
        params.append(criteria.date_from.isoformat())
    if criteria.date_to is not None:
        parts.append("r.main_date <= ?")
        params.append(criteria.date_to.isoformat())
    if criteria.total_min is not None:
        parts.append("r.value_minor >= ?")
        params.append(criteria.total_min)
    if criteria.total_max is not None:
        parts.append("r.value_minor <= ?")
        params.append(criteria.total_max)
    if criteria.currency is not None:
        parts.append("r.currency = ?")
        params.append(criteria.currency)
    if plan.needs_checking:
        parts.append("r.check_count > 0")
    if criteria.flagged_only:
        parts.append("EXISTS (SELECT 1 FROM invoice_record_flags f WHERE f.record_id = r.id)")
    parts.append(f"({HIDDEN})")
    return " AND ".join(parts), params


_Cte = tuple[str, list[object]]


def _pdf_ctes(plan: Plan, spec: _Spec, cut: int) -> tuple[list[_Cte], list[str], list[str]]:
    """Statements of the PDF branch: its materialised set, its cut rows, and its count term."""
    where, params = _pdf_clause(plan)
    materialised = (
        f"v AS MATERIALIZED (SELECT {PDF_SOURCE_RANK} AS src, r.id AS rid, {spec.pdf_key} AS k "
        f"FROM {PDF_FROM} WHERE {where})"
    )
    cut_rows = f"ptop AS (SELECT src, rid, k FROM v ORDER BY {spec.merge_order} LIMIT ?)"
    return (
        [(materialised, params), (cut_rows, [cut])],
        ["SELECT src, rid, k FROM ptop"],
        ["(SELECT COUNT(*) FROM v)"],
    )


def _xml_ctes(plan: Plan, spec: _Spec, cut: int) -> tuple[list[_Cte], list[str], list[str]]:
    """Statements of the XML branch: without a filter the sort index and the table count."""
    where, params = where_clause(plan.criteria)
    if not has_filter(plan.criteria):
        cut_rows = (
            f"xtop AS (SELECT 0 AS src, i.id AS rid, {spec.xml_key} AS k FROM invoices i "
            f"ORDER BY {spec.xml_key} {spec.direction}, i.id {spec.direction} LIMIT ?)"
        )
        return (
            [(cut_rows, [cut])],
            ["SELECT src, rid, k FROM xtop"],
            ["(SELECT COUNT(*) FROM invoices)"],
        )
    materialised = (
        f"xv AS MATERIALIZED (SELECT i.id AS rid, {spec.xml_key} AS k FROM invoices i "
        f"WHERE {where})"
    )
    cut_rows = f"xtop AS (SELECT 0 AS src, rid, k FROM xv ORDER BY {spec.merge_order} LIMIT ?)"
    return (
        [(materialised, params), (cut_rows, [cut])],
        ["SELECT src, rid, k FROM xtop"],
        ["(SELECT COUNT(*) FROM xv)"],
    )


def page_query(plan: Plan, sort: InvoiceSort, limit: int, offset: int) -> tuple[str, list[object]]:
    """SQL of one page: the count and the rows of the page, ordered (NULLs last, source, id).

    The first column is the count of every matching row; the next ones are the page row (the
    source, the record id, the display columns, the copies, the sort key). A page past the end
    gives the count and one row whose source is NULL.
    """
    spec = _SPECS[sort]
    # A page past the largest row number of SQLite still has to bind: the cut is clamped to it.
    cut = min(offset + limit, _SQLITE_MAX_INT)
    ctes: list[_Cte] = []
    arms: list[str] = []
    counts: list[str] = []
    if plan.pdf_sources:
        found, arm, count = _pdf_ctes(plan, spec, cut)
        ctes.extend(found)
        arms.extend(arm)
        counts.extend(count)
    if plan.xml:
        found, arm, count = _xml_ctes(plan, spec, cut)
        ctes = found + ctes
        arms = arm + arms
        counts = count + counts
    merged = " UNION ALL ".join(arms)
    ctes.append(
        (
            f"page AS (SELECT src, rid, k FROM ({merged}) ORDER BY {spec.merge_order} "
            "LIMIT ? OFFSET ?)",
            [limit, offset],
        )
    )
    ctes.append((f"tot AS (SELECT {' + '.join(counts)} AS total)", []))
    with_clause = ", ".join(text for text, _ in ctes)
    sql = (
        f"WITH {with_clause} SELECT tot.total, {DISPLAY_COLUMNS} FROM tot LEFT JOIN page p ON 1 "
        "LEFT JOIN invoices i ON p.src = 0 AND i.id = p.rid "
        "LEFT JOIN document_records r ON p.src > 0 AND r.id = p.rid "
        "LEFT JOIN invoice_records s ON s.record_id = r.id "
        f"ORDER BY (p.k IS NULL), p.k {spec.direction}, p.src ASC, p.rid {spec.direction}"
    )
    return sql, [value for _, values in ctes for value in values]


def xml_totals_query(plan: Plan) -> tuple[str, list[object]]:
    """Per currency: count and minor-unit sums of the XML invoices (as the M13 totals)."""
    where, params = where_clause(plan.criteria)
    sql = (
        "SELECT i.currency, COUNT(*), SUM(i.subtotal_minor), SUM(i.vat_minor), "
        f"SUM(i.total_minor) FROM invoices i WHERE {where} GROUP BY i.currency"
    )
    return sql, params


def pdf_members_query(plan: Plan) -> tuple[str, list[object]]:
    """The PDF and scan records in a total, streamed in group order: one row per record.

    Columns: currency, summable, subtotal minor, VAT minor, total minor, group key. Only records
    with a currency and a total are in a total; the group key is the one of ``copy_queries``.
    """
    where, params = _pdf_clause(plan)
    sql = (
        f"SELECT r.currency, {SUMMABLE}, s.subtotal_minor, s.vat_minor, r.value_minor, "
        f"{GROUP_KEY} FROM {PDF_FROM} WHERE {where} AND r.currency IS NOT NULL "
        f"AND r.value IS NOT NULL ORDER BY {GROUP_KEY}"
    )
    return sql, params


def without_currency_query(plan: Plan) -> tuple[str, list[object]]:
    """How many PDF and scan records in the filters have a total and no currency."""
    where, params = _pdf_clause(plan)
    sql = (
        f"SELECT COUNT(*) FROM {PDF_FROM} WHERE {where} "
        "AND r.currency IS NULL AND r.value IS NOT NULL"
    )
    return sql, params
