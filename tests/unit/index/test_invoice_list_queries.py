"""SQL of the combined invoice list (M15-T28): the branch plan, one hiding condition, the plans.

The hiding condition is defined once (``HIDDEN``) and every query that counts or lists PDF records
must contain it. The query plans are checked on a migrated index: the hiding sub-queries search
indexes and never scan a table.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceSource
from docsearch.index.invoice_filters import InvoiceCriteria
from docsearch.index.invoice_list_queries import (
    HIDDEN,
    page_query,
    pdf_members_query,
    plan_of,
    without_currency_query,
)
from docsearch.index.migrate import open_migrated_index

ALL = InvoiceCriteria()


def test_all_sources_read_both_branches_and_flagged_only_keeps_the_pdf_branch() -> None:
    # M15-T29: flagged_only lists the flagged PDF and scan records too (the flag filter is in the
    # PDF branch's WHERE clause), so the PDF branch stays.
    plan = plan_of(ALL, ALL_SOURCES, needs_checking=False)
    assert plan.xml is True
    assert plan.pdf_sources == ("text", "scan")
    flagged = plan_of(InvoiceCriteria(flagged_only=True), ALL_SOURCES, needs_checking=False)
    assert flagged.xml is True and flagged.pdf_sources == ("text", "scan")


def test_needs_checking_drops_the_xml_branch_and_a_source_selects_its_own_text() -> None:
    checking = plan_of(ALL, ALL_SOURCES, needs_checking=True)
    assert checking.xml is False
    assert checking.pdf_sources == ("text", "scan")
    scans = plan_of(ALL, frozenset({InvoiceSource.SCAN}), needs_checking=False)
    assert scans.xml is False and scans.pdf_sources == ("scan",)
    assert plan_of(ALL, frozenset({InvoiceSource.XML}), needs_checking=True).empty


def test_the_hiding_condition_is_in_every_query_of_a_pdf_record() -> None:
    plan = plan_of(ALL, ALL_SOURCES, needs_checking=False)
    for sort in InvoiceSort:
        page_sql, _ = page_query(plan, sort, 10, 0)
        assert page_sql.count(HIDDEN) == 1, sort  # the one PDF set of the page
    members_sql, _ = pdf_members_query(plan)
    assert HIDDEN in members_sql
    without_sql, _ = without_currency_query(plan)
    assert HIDDEN in without_sql


def test_the_page_counts_the_pdf_records_in_one_materialised_set() -> None:
    plan = plan_of(ALL, ALL_SOURCES, needs_checking=False)
    sql, _ = page_query(plan, InvoiceSort.TOTAL_ASC, 5, 10)
    assert sql.count("MATERIALIZED") == 1  # the PDF set only: no XML filter, sort index instead
    assert "CROSS JOIN invoice_records" in sql
    assert "+r.doc_type" in sql
    filtered = plan_of(InvoiceCriteria(total_min=100), ALL_SOURCES, needs_checking=False)
    sql, _ = page_query(filtered, InvoiceSort.TOTAL_ASC, 5, 10)
    assert sql.count("MATERIALIZED") == 2  # the PDF set and the filtered XML set


def test_the_hiding_subqueries_search_indexes_and_never_scan(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        plan = plan_of(ALL, ALL_SOURCES, needs_checking=False)
        sql, params = page_query(plan, InvoiceSort.DATE_DESC, 10, 0)
        details = [
            str(row[3]) for row in conn.execute(f"EXPLAIN QUERY PLAN {sql}", params).fetchall()
        ]
        assert not any(detail.startswith("SCAN h") for detail in details), details
        searches = [detail for detail in details if "SEARCH h USING" in detail]
        # one probe by PDF file, one by serial and number, one through the linked PDF's hash
        assert len(searches) == 3, details
        assert all("INDEX" in detail for detail in searches), details
    finally:
        conn.close()
