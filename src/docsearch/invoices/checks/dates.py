"""Rule ``date``: the issue date is not after today and not before 2018-01-01; the signing date
is not before the issue date. Each problem gives one flag. ``today`` comes from the context.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.base import CheckContext, flag

EARLIEST_ISSUE: Final = date(2018, 1, 1)


class DateCheck:
    """Issue date and signing date."""

    code = "date"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        if invoice.issue_date > ctx.today:
            yield flag(self.code, ("problem", "future"))
        elif invoice.issue_date < EARLIEST_ISSUE:
            yield flag(self.code, ("problem", "too_old"))
        signing = invoice.signing_date
        if signing is not None and signing < invoice.issue_date:
            yield flag(self.code, ("problem", "signed_before_issue"))
