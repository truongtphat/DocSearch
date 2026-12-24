"""Checks of an invoice read from a PDF or a scan (M15-T29, D-118).

A read invoice has only some values: the ones DocSearch read and is sure of. The caller passes
settled values only; an uncertain value is None. The M13 check classes run on an ``EInvoice``
built with neutral values for what they do not look at, so no rule is copied here. A check runs
only when every value it needs is there:

- ``tax_code``: the seller and/or buyer code. A seller code that was not read gives no flag.
- ``total``: subtotal, VAT, total and currency, and the total higher than subtotal + VAT. A
  lower total can be a discount, which is not read, so it never gives a flag.
- ``date``: the issue date. The signing date is not read.
- ``words``: the words, the total and the currency.
- ``line_amount``, ``rate_sum``, ``vat_rate``, ``currency``: never. Lines, rates and the
  exchange rate are not read.

``TotalCheck`` accepts a total within one currency unit of the sum, so a total higher by one unit
gives no flag and by two gives one. Nothing is logged; flags carry codes and numbers only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceFlag, Party
from docsearch.invoices.checks.base import CheckContext
from docsearch.invoices.checks.dates import DateCheck
from docsearch.invoices.checks.tax_code import TaxCodeCheck
from docsearch.invoices.checks.total import TotalCheck
from docsearch.invoices.checks.words import WordsCheck

_NEUTRAL_DATE: Final = date(2018, 1, 1)  # read only by the date rule, which needs an issue date
_NEUTRAL_FORM: Final = "1"
_NEUTRAL_SERIAL: Final = "C"
_NEUTRAL_NUMBER: Final = "1"
_NEUTRAL_CURRENCY: Final = "VND"
_SELLER_MISSING: Final = (("party", "seller"),)


@dataclass(frozen=True, slots=True)
class ReadInvoice:
    """The values of an invoice read from its pages. Every value is optional.

    Attributes:
        seller_tax_code: Seller tax code as written.
        buyer_tax_code: Buyer tax code as written.
        issue_date: Issue date.
        currency: Currency code, three upper-case letters.
        subtotal: Total before VAT.
        vat_total: Total VAT.
        total: Total payable.
        total_in_words: Total in words as written.
    """

    seller_tax_code: str | None = None
    buyer_tax_code: str | None = None
    issue_date: date | None = None
    currency: str | None = None
    subtotal: Decimal | None = None
    vat_total: Decimal | None = None
    total: Decimal | None = None
    total_in_words: str | None = None


def _neutral(read: ReadInvoice) -> EInvoice:
    """An ``EInvoice`` of the read values. Placeholders are read by no rule that runs on them."""
    return EInvoice(
        form=_NEUTRAL_FORM,
        serial=_NEUTRAL_SERIAL,
        number=_NEUTRAL_NUMBER,
        issue_date=read.issue_date or _NEUTRAL_DATE,
        currency=read.currency or _NEUTRAL_CURRENCY,
        seller=Party(name="", tax_code=read.seller_tax_code),
        buyer=Party(name="", tax_code=read.buyer_tax_code),
        lines=(),
        rate_summaries=(),
        subtotal=read.subtotal,
        vat_total=read.vat_total,
        discount_total=None,
        total=read.total or Decimal(0),
        total_in_words=read.total_in_words,
    )


def _tax_flags(read: ReadInvoice, invoice: EInvoice, ctx: CheckContext) -> list[InvoiceFlag]:
    """The tax code rule; a seller code that was not read never gives a flag."""
    found = list(TaxCodeCheck().check(invoice, ctx))
    if read.seller_tax_code is not None:
        return found
    return [item for item in found if item.values != _SELLER_MISSING]


def _total_applies(read: ReadInvoice) -> bool:
    """Subtotal, VAT, total and currency are there and the total is higher than their sum."""
    if read.subtotal is None or read.vat_total is None or read.total is None:
        return False
    if read.currency is None:
        return False
    return read.total > read.subtotal + read.vat_total


def check_read_invoice(read: ReadInvoice, ctx: CheckContext) -> tuple[InvoiceFlag, ...]:
    """The flags of the rules whose values are all there, in check order (tax code, total, date,
    words). Nothing is flagged for a value that is missing."""
    invoice = _neutral(read)
    flags: list[InvoiceFlag] = []
    if read.seller_tax_code is not None or read.buyer_tax_code is not None:
        flags.extend(_tax_flags(read, invoice, ctx))
    if _total_applies(read):
        flags.extend(TotalCheck().check(invoice, ctx))
    if read.issue_date is not None:
        flags.extend(DateCheck().check(invoice, ctx))
    if read.total_in_words is not None and read.total is not None and read.currency is not None:
        flags.extend(WordsCheck().check(invoice, ctx))
    return tuple(flags)
