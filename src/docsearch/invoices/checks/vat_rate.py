"""Rule ``vat_rate``: every line and every summary row carries an allowed rate: 0%, 5%, 8%,
10%, KCT, KKKNT or KHAC:<number>%.

One flag per distinct refused rate, not per line: a wrong rate is one fault that the lines and the
summary row share. The flag names the first place it is written and how many places use it.
"""

from __future__ import annotations

from collections.abc import Iterator

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.amounts import EXEMPT_RATES, parse_rate
from docsearch.invoices.checks.base import CheckContext, flag


def _allowed(rate: str | None) -> bool:
    if rate is None:
        return False
    return rate in EXEMPT_RATES or parse_rate(rate) is not None


def _refused_places(invoice: EInvoice) -> dict[str | None, list[tuple[str, int]]]:
    """Each refused rate text with the places that write it: ("line" | "row", position)."""
    places: dict[str | None, list[tuple[str, int]]] = {}
    for position, item in enumerate(invoice.lines, start=1):
        if not _allowed(item.vat_rate):
            places.setdefault(item.vat_rate, []).append(("line", position))
    for position, row in enumerate(invoice.rate_summaries, start=1):
        if not _allowed(row.vat_rate):
            places.setdefault(row.vat_rate, []).append(("row", position))
    return places


class VatRateCheck:
    """Rates written on the lines and in the tax summary."""

    code = "vat_rate"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        for places in _refused_places(invoice).values():
            where, position = places[0]
            yield flag(self.code, (where, str(position)), ("count", str(len(places))))
