"""Rule ``rate_sum``: the tax summary must agree with the lines, row by row.

Per rate row: the taxable base is the goods lines of that rate less its discount lines; it must
match the row's taxable amount within one unit. For a numeric rate the VAT must match the
taxable amount x rate within one unit; KCT and KKKNT rows carry no VAT. A rate that appears on
the lines but has no summary row is a failure too.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceFlag, InvoiceLine, RateSummary
from docsearch.invoices.checks.amounts import (
    EXEMPT_RATES,
    decimal_text,
    parse_rate,
    percent_of,
    round_unit,
    unit,
)
from docsearch.invoices.checks.base import CheckContext, flag

_CODE = "rate_sum"


def _net_base(rate: str, goods: Sequence[InvoiceLine], discounts: Sequence[InvoiceLine]) -> Decimal:
    base = sum((i.amount or Decimal(0) for i in goods if i.vat_rate == rate), Decimal(0))
    return base - sum((i.amount or Decimal(0) for i in discounts if i.vat_rate == rate), Decimal(0))


def _vat_problem(invoice: EInvoice, row: RateSummary) -> tuple[Decimal, Decimal | None] | None:
    """(expected, found) when the VAT of a numeric row is wrong; None when it is right or
    the rate is not numeric (the vat_rate rule reports that)."""
    if row.vat_rate in EXEMPT_RATES:
        return (Decimal(0), row.vat_amount) if row.vat_amount is not None else None
    rate = parse_rate(row.vat_rate)
    if rate is None:
        return None
    expected = round_unit(percent_of(row.taxable_amount, rate), invoice.currency)
    if row.vat_amount is None or abs(expected - row.vat_amount) > unit(invoice.currency):
        return expected, row.vat_amount
    return None


def _row_flag(
    invoice: EInvoice,
    position: int,
    row: RateSummary,
    goods: Sequence[InvoiceLine],
    discounts: Sequence[InvoiceLine],
) -> InvoiceFlag | None:
    """At most one flag per row: the base is checked first, then the VAT."""
    base = _net_base(row.vat_rate, goods, discounts)
    if abs(base - row.taxable_amount) > unit(invoice.currency):
        return flag(
            _CODE,
            ("row", str(position)),
            ("part", "base"),
            ("expected", decimal_text(base)),
            ("found", decimal_text(row.taxable_amount)),
        )
    vat = _vat_problem(invoice, row)
    if vat is None:
        return None
    expected, found = vat
    return flag(
        _CODE,
        ("row", str(position)),
        ("part", "vat"),
        ("expected", decimal_text(expected)),
        ("found", "none" if found is None else decimal_text(found)),
    )


def _missing_rate_flags(invoice: EInvoice) -> Iterator[InvoiceFlag]:
    """One flag per rate used on a line that has no summary row; the first line is named."""
    summarised = {row.vat_rate for row in invoice.rate_summaries}
    reported: set[str] = set()
    for position, item in enumerate(invoice.lines, start=1):
        rate = item.vat_rate
        if rate is None or rate in summarised or rate in reported:
            continue
        reported.add(rate)
        yield flag(_CODE, ("line", str(position)), ("part", "summary"))


class RateSumCheck:
    """Tax summary rows against the lines, and rates used on lines without a summary row."""

    code = _CODE

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        goods = [item for item in invoice.lines if not item.is_discount_line]
        discounts = [item for item in invoice.lines if item.is_discount_line]
        for position, row in enumerate(invoice.rate_summaries, start=1):
            problem = _row_flag(invoice, position, row, goods, discounts)
            if problem is not None:
                yield problem
        yield from _missing_rate_flags(invoice)
