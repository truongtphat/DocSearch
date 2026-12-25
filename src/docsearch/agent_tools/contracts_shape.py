"""Shaping of the ``get_contracts`` rows and totals (M15-T15).

A details row has six keys: the document type, the contract id, the file to open with ``read_page``
(``document_id``), the file name only, the values to check and the copies. Number, title, dates,
currency, parties and value are read from the text, so they appear only in ``content`` for a text
client. Amounts are exact decimals as strings, dates ISO, as in the CLI.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE
from docsearch.agent_tools.record_shape import amount_text, iso_text
from docsearch.agent_tools.shaping import file_name_of
from docsearch.domain.contract_query import ContractRow
from docsearch.domain.document_fields import DocumentType
from docsearch.domain.document_lists import DocumentTotals


def details_row(row: ContractRow) -> dict[str, object]:
    """One contract at file-details level: the six keys, nothing read from the text."""
    item = row.summary
    return {
        "document_type": DocumentType.CONTRACT.value,
        "contract_id": item.id,
        "document_id": item.file_id,
        "file_name": file_name_of(row.path),
        "to_check": item.check_count,
        "copies": item.copies,
    }


def _content(row: ContractRow) -> dict[str, object]:
    item = row.summary
    return {
        "notice": DOCUMENT_CONTENT_NOTICE,
        "number": item.number,
        "title": item.title,
        "signing_date": iso_text(item.main_date),
        "end_date": iso_text(item.end_date),
        "parties": list(row.parties),
        "value": amount_text(item.value),
        "currency": item.currency,
        "value_settled": item.value_settled,
        "appendix_of": row.appendix_of,
    }


def text_row(row: ContractRow, extra: Mapping[str, object] | None = None) -> dict[str, object]:
    """The details row plus ``content``; ``extra`` (the source and fields, ``with_fields``)
    goes inside ``content`` as well."""
    data = details_row(row)
    content = _content(row)
    if extra is not None:
        content.update(extra)
    data["content"] = content
    return data


def totals_list(totals: Sequence[DocumentTotals]) -> list[dict[str, object]]:
    """The totals per currency: contracts, the settled total and the values to check."""
    return [
        {
            "currency": line.currency,
            "count": line.count,
            "total": f"{line.total:f}",
            "to_check": line.to_check,
        }
        for line in totals
    ]
