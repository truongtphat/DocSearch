"""Rule ``currency``: an invoice in a currency other than VND must give its exchange rate."""

from __future__ import annotations

from collections.abc import Iterator

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.base import CheckContext, flag

_DOMESTIC: str = "VND"


class CurrencyCheck:
    """Foreign-currency invoices without an exchange rate."""

    code = "currency"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        if invoice.currency != _DOMESTIC and invoice.exchange_rate is None:
            yield flag(self.code, ("currency", invoice.currency))
