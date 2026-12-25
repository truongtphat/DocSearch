"""The ``get_invoices`` tool: the invoices of the index, from XML and from PDFs and scans (M13-T16).

Rows come from one page of ``InvoiceListService.list``, which gives the file paths with the page,
so a row costs no read. A details client gets the file name, the ref, the source and the counts;
a client with text access also gets the parties, tax codes and amounts, wrapped as document
content, and the totals per currency. ``with_fields`` (text access only) adds the values read
from each PDF or scan. ``document_id`` is the file ``read_page`` opens.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolResult
from docsearch.agent_tools.invoices_args import invoice_query_of, schema
from docsearch.agent_tools.invoices_shape import details_row, text_row, totals_list
from docsearch.agent_tools.list_args import flag_argument
from docsearch.agent_tools.record_shape import field_row
from docsearch.domain.agent import AgentAccess
from docsearch.domain.invoice_list import (
    InvoiceListQuery,
    InvoiceListTotalsReport,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.services.invoice_list import InvoiceListService

_LIST_DESCRIPTION: Final = (
    "List the invoices in the indexed folders: e-invoices (XML) and invoices read from PDF and "
    "scan files. Filter by source, seller, buyer, tax code, total, issue date, flags, currency "
    "or needs_checking; sort and page. Each row has a ref, the source, document_id (give it to "
    "read_page to open the file), file_name and counts. XML rows also have form, serial, number, "
    "date, currency and flag codes. When the user allowed document text, rows also carry the "
    "seller, buyer, tax codes and amounts, and with_fields the values read from PDF and scan "
    "invoices. Amounts not settled are left out of the totals."
)


class InvoicesTool:
    """Lists invoices over the invoice list service. Implements ``Tool`` (base.py)."""

    name: str = "get_invoices"
    description: str = _LIST_DESCRIPTION

    def __init__(self, invoices: InvoiceListService) -> None:
        self._invoices = invoices

    def input_schema(self) -> Mapping[str, object]:
        """The JSON Schema of the arguments."""
        return schema()

    def available(self, access: AgentAccess) -> bool:
        """Listed and callable for file details and for document text."""
        return access is not AgentAccess.NONE

    def run(self, arguments: Mapping[str, object], access: AgentAccess) -> ToolResult:
        """One page of invoices; text fields and totals only for a text client."""
        query = invoice_query_of(arguments)
        with_text = access is AgentAccess.TEXT
        with_fields = flag_argument(arguments, "with_fields") and with_text
        page = self._invoices.list(query)
        rows = [self._row(row, page.file_paths, with_text, with_fields) for row in page.items]
        data: dict[str, object] = {
            "total_count": page.total,
            "page": query.base.offset // query.base.limit + 1,
            "page_size": query.base.limit,
            "invoices": rows,
        }
        if with_text:
            data["content"] = self._content(query)
        return ToolResult(data=data, count=len(rows), text_returned=with_text and bool(rows))

    def _row(
        self,
        row: InvoiceRow,
        file_paths: Mapping[int, Path],
        with_text: bool,
        with_fields: bool,
    ) -> dict[str, object]:
        if not with_text:
            return details_row(row, file_paths)
        if with_fields and row.source is not InvoiceSource.XML:
            fields = self._fields(row.id)
            return text_row(row, file_paths, with_fields=True, fields=fields)
        return text_row(row, file_paths)

    def _fields(self, record_id: int) -> Sequence[dict[str, object]] | None:
        """The values of one PDF or scan record; None when the record is gone meanwhile."""
        detail = self._invoices.show_record(record_id)
        if detail is None:
            return None
        return [field_row(field) for field in detail.stored.record.fields]

    def _content(self, query: InvoiceListQuery) -> dict[str, object]:
        report: InvoiceListTotalsReport = self._invoices.totals(query)
        return {
            "notice": DOCUMENT_CONTENT_NOTICE,
            "totals": totals_list(report.lines),
            "without_currency": report.without_currency,
        }
