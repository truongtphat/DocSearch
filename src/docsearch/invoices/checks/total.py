"""Rule ``total``: the total payable is the subtotal plus the VAT total, or that sum less the
discount total (both conventions are accepted: vendors differ on whether TgTCThue is net of the
discount). Each reading is compared within one currency unit; a missing part counts as zero.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.amounts import decimal_text, unit
from docsearch.invoices.checks.base import CheckContext, flag


class TotalCheck:
    """One flag when the total matches neither convention."""

    code = "total"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        subtotal = invoice.subtotal or Decimal(0)
        vat_total = invoice.vat_total or Decimal(0)
        discount = invoice.discount_total or Decimal(0)
        gross = subtotal + vat_total
        tolerance = unit(invoice.currency)
        if abs(invoice.total - gross) <= tolerance:
            return
        if abs(invoice.total - (gross - discount)) <= tolerance:
            return
        yield flag(
            self.code,
            ("expected", decimal_text(gross)),
            ("found", decimal_text(invoice.total)),
        )
