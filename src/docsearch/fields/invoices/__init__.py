"""The invoice reader (M15-T13): recognises an invoice without XML and reads its fields from the
word boxes of its pages. Not registered in the product yet (M15-T27). Layer: infrastructure
(fields); depends on ``text``, ``domain``, ``config`` and ``common`` only."""

from __future__ import annotations

from docsearch.fields.invoices.reader import InvoiceReader

__all__ = ["InvoiceReader"]
