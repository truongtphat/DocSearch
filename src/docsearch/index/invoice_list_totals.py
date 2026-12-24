"""Totals of the combined invoice list (M15-T28): groups of PDF records, counted once each.

XML invoices add their minor-unit sums as M13 does. A PDF or scan group is the records with one
copy key (or, without a key, one content hash). A group counts once when its records agree on one
settled (currency, subtotal, VAT, total); otherwise each currency it has is one "to check" and
nothing of it is summed. The copies of a group are the records left out. All sums are exact
integers of minor units, converted to ``Decimal`` at the end. Nothing here logs.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from docsearch.domain.invoice_list import InvoiceListTotals, InvoiceListTotalsReport
from docsearch.index.invoice_rows import from_minor

# One PDF or scan record of a group: currency, summable, subtotal, VAT, total (minor units).
Member = tuple[str, bool, int | None, int | None, int | None]
_Settled = tuple[str, int | None, int | None, int]


def _agreed(settled: Sequence[_Settled]) -> _Settled | None:
    """The one value the settled members agree on, or None.

    Currency and total must be the same. A subtotal or VAT that is missing agrees with any
    value; two present values that differ do not agree. The sum uses the value that is there.
    """
    currencies = {item[0] for item in settled}
    totals = {item[3] for item in settled}
    subtotals = {item[1] for item in settled} - {None}
    vats = {item[2] for item in settled} - {None}
    if len(currencies) != 1 or len(totals) != 1 or len(subtotals) > 1 or len(vats) > 1:
        return None
    (currency,) = currencies
    (total,) = totals
    return (currency, next(iter(subtotals), None), next(iter(vats), None), total)


@dataclass
class ListTally:
    """Totals per currency, filled one XML row set and one group at a time."""

    counts: Counter[str] = field(default_factory=Counter)
    subtotals: Counter[str] = field(default_factory=Counter)
    vats: Counter[str] = field(default_factory=Counter)
    totals: Counter[str] = field(default_factory=Counter)
    to_check: Counter[str] = field(default_factory=Counter)
    copies: Counter[str] = field(default_factory=Counter)

    def add_xml(
        self,
        currency: str,
        count: int,
        subtotal_minor: int | None,
        vat_minor: int | None,
        total_minor: int | None,
    ) -> None:
        """Add the XML invoices of one currency (their sums are already in minor units)."""
        self.counts[currency] += count
        self.subtotals[currency] += subtotal_minor or 0
        self.vats[currency] += vat_minor or 0
        self.totals[currency] += total_minor or 0

    def add_group(self, members: Sequence[Member]) -> None:
        """Count one group of PDF or scan records; it is summed only when one settled value."""
        settled = [
            (currency, subtotal, vat, total)
            for currency, summable, subtotal, vat, total in members
            if summable and total is not None
        ]
        summed_in = self._sum_single(_agreed(settled))
        for currency, copies_here in Counter(member[0] for member in members).items():
            if currency != summed_in:
                self.to_check[currency] += 1
            self.copies[currency] += copies_here - 1

    def _sum_single(self, agreed: _Settled | None) -> str | None:
        """Add the agreed value of a group; the currency it went to, or None."""
        if agreed is None:
            return None
        currency, subtotal, vat, total = agreed
        self.counts[currency] += 1
        self.subtotals[currency] += subtotal or 0
        self.vats[currency] += vat or 0
        self.totals[currency] += total or 0
        return currency

    def report(self, without_currency: int) -> InvoiceListTotalsReport:
        """The totals per currency seen, sorted by code, with the records without currency."""
        codes = sorted(set(self.counts) | set(self.to_check) | set(self.copies))
        lines = tuple(
            InvoiceListTotals(
                currency=code,
                count=self.counts[code],
                subtotal=from_minor(self.subtotals[code]),
                vat_total=from_minor(self.vats[code]),
                total=from_minor(self.totals[code]),
                to_check=self.to_check[code],
                copies=self.copies[code],
            )
            for code in codes
        )
        return InvoiceListTotalsReport(lines=lines, without_currency=without_currency)
