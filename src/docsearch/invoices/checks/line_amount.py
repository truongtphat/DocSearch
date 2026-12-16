"""Rule ``line_amount``: quantity x unit price - discount must equal the line amount, within one
currency unit. Lines missing the quantity, the unit price or the amount are skipped; discount
lines (TChat = 3) are not checked here.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.amounts import decimal_text, round_unit, unit
from docsearch.invoices.checks.base import CheckContext, flag


class LineAmountCheck:
    """One flag per goods line whose amount does not match quantity x price."""

    code = "line_amount"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        tolerance = unit(invoice.currency)
        for position, item in enumerate(invoice.lines, start=1):
            if item.is_discount_line or item.amount is None:
                continue
            if item.quantity is None or item.unit_price is None:
                continue
            discount = item.discount or Decimal(0)
            expected = round_unit(item.quantity * item.unit_price - discount, invoice.currency)
            if abs(expected - item.amount) > tolerance:
                yield flag(
                    self.code,
                    ("line", str(position)),
                    ("expected", decimal_text(expected)),
                    ("found", decimal_text(item.amount)),
                )
