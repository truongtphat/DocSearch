"""The ``get_contracts`` tool: the contracts of the index, with the filters of the CLI (M15-T15).

A details client gets the contract id, the file name and the counts. A client with text access
also gets the number, title, dates, parties and value, wrapped as document content, and the totals
per currency. ``with_fields`` (text access only) adds the source and every value read from the
contract. Nothing is read per row unless ``with_fields`` is on.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolResult
from docsearch.agent_tools.contracts_args import contract_query_of, schema
from docsearch.agent_tools.contracts_shape import details_row, text_row, totals_list
from docsearch.agent_tools.list_args import flag_argument
from docsearch.agent_tools.record_shape import field_row
from docsearch.domain.agent import AgentAccess
from docsearch.domain.contract_query import ContractRow
from docsearch.services.contracts import ContractService

_LIST_DESCRIPTION: Final = (
    "List the contracts in the indexed folders, filtered by party, tax code, value, signing date, "
    "end date, currency or needs_checking; sort and page. Each row has contract_id, document_id "
    "(give it to read_page to open the file), file_name, values to check and copies. When the "
    "user allowed document text, rows also carry the number, title, dates, parties and value, "
    "with_fields the values read from each contract, and the totals per currency are given. "
    "Values not settled are left out of the totals."
)


class ContractsTool:
    """Lists contracts over the contract service. Implements ``Tool`` (base.py)."""

    name: str = "get_contracts"
    description: str = _LIST_DESCRIPTION

    def __init__(self, contracts: ContractService) -> None:
        self._contracts = contracts

    def input_schema(self) -> Mapping[str, object]:
        """The JSON Schema of the arguments."""
        return schema()

    def available(self, access: AgentAccess) -> bool:
        """Listed and callable for file details and for document text."""
        return access is not AgentAccess.NONE

    def run(self, arguments: Mapping[str, object], access: AgentAccess) -> ToolResult:
        """One page of contracts; text fields and totals only for a text client."""
        query = contract_query_of(arguments)
        with_text = access is AgentAccess.TEXT
        with_fields = flag_argument(arguments, "with_fields") and with_text
        page = self._contracts.list(query)
        rows = [self._row(row, with_text, with_fields) for row in page.items]
        data: dict[str, object] = {
            "total_count": page.total,
            "page": query.offset // query.limit + 1,
            "page_size": query.limit,
            "contracts": rows,
        }
        if with_text:
            data["content"] = {
                "notice": DOCUMENT_CONTENT_NOTICE,
                "totals": totals_list(self._contracts.totals(query)),
            }
        return ToolResult(data=data, count=len(rows), text_returned=with_text and bool(rows))

    def _row(self, row: ContractRow, with_text: bool, with_fields: bool) -> dict[str, object]:
        if not with_text:
            return details_row(row)
        if not with_fields:
            return text_row(row)
        return text_row(row, self._extra_of(row.summary.id))

    def _extra_of(self, contract_id: int) -> dict[str, object]:
        """The record's source and values; both None when the contract is gone meanwhile."""
        detail = self._contracts.show(contract_id)
        if detail is None:
            return {"source": None, "fields": None}
        record = detail.stored.record
        return {
            "source": record.source.value,
            "fields": [field_row(field) for field in record.fields],
        }
