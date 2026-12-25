"""The detail of one XML invoice with the paths of its files (M13-T08; moved in M15-T14).

Shared by the XML invoice service and the combined invoice list, so that the two read an XML
invoice the same way. Nothing here logs: invoice text is private.
"""

from __future__ import annotations

from docsearch.domain.invoice import StoredInvoice
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.index.unit_of_work import UnitOfWork


def invoice_detail(uow: UnitOfWork, stored: StoredInvoice | None) -> InvoiceDetail | None:
    """The invoice with the paths of its XML and linked PDF; None when it is not stored."""
    if stored is None:
        return None
    xml = uow.files.get_by_id(stored.file_id)
    if xml is None:
        return None
    pdf = None if stored.pdf_file_id is None else uow.files.get_by_id(stored.pdf_file_id)
    return InvoiceDetail(
        stored=stored,
        xml_path=xml.path,
        pdf_path=None if pdf is None else pdf.path,
    )
