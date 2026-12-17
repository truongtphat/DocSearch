"""The ``get_invoices`` tool: the e-invoices of the index, with the filters of the CLI (M13-T16).

Clients with file details get the invoice ids, file names and the non-content fields. Clients with
text access also get the parties, tax codes and amounts, wrapped as document content, and the
totals per currency. The list, its order and its paging are those of ``InvoiceService.list``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolResult
from docsearch.agent_tools.invoices_args import invoice_query_of, schema
from docsearch.agent_tools.invoices_shape import details_row, text_row, totals_list
from docsearch.domain.agent import AgentAccess
from docsearch.domain.invoice import InvoiceSummary
from docsearch.domain.invoice_query import InvoiceDetail, InvoiceQuery
from docsearch.services.invoices import InvoiceService

_LIST_DESCRIPTION: Final = (
    "List the e-invoices in the indexed folders, filtered by seller, buyer, tax code, total, "
    "issue date, flags or currency, in a sort order, with pages. Returns the invoice id, file "
    "name, form, serial, number, date, currency, flag codes and whether a PDF is linked. When the "
    "user allowed document text it also returns the seller, buyer, tax codes and amounts."
)


class InvoicesTool:
    """Lists invoices over the invoice service. Implements ``Tool`` (base.py)."""

    name: str = "get_invoices"
    description: str = _LIST_DESCRIPTION

    def __init__(self, invoices: InvoiceService) -> None:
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
        page = self._invoices.list(query)
        details = self._details(page.items)
        with_text = access is AgentAccess.TEXT
        rows = [text_row(detail) if with_text else details_row(detail) for detail in details]
        data: dict[str, object] = {
            "total_count": page.total,
            "page": query.offset // query.limit + 1,
            "page_size": query.limit,
            "invoices": rows,
        }
        if with_text:
            data["content"] = self._content(query)
        return ToolResult(data=data, count=len(rows), text_returned=with_text and bool(rows))

    def _details(self, items: Sequence[InvoiceSummary]) -> list[InvoiceDetail]:
        """The file details of each listed invoice, in list order.

        An invoice removed after the list was read is left out, as the CLI does.
        """
        found: list[InvoiceDetail] = []
        for item in items:
            detail = self._invoices.show(item.id)
            if detail is not None:
                found.append(detail)
        return found

    def _content(self, query: InvoiceQuery) -> dict[str, object]:
        return {
            "notice": DOCUMENT_CONTENT_NOTICE,
            "totals": totals_list(self._invoices.totals(query)),
        }
