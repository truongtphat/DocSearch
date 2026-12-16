"""Invoice checks (M13-T04): rule plugins that flag a parsed e-invoice. Nothing is corrected.

``builtin_checks()`` lists the eight rules of the plan in table order; ``builtin_check_registry()``
registers them. A new rule is one module and one registration, with no edit to ``base``.
"""

from __future__ import annotations

from docsearch.invoices.checks.base import (
    CheckContext,
    InvoiceCheck,
    InvoiceCheckError,
    InvoiceCheckRegistry,
)
from docsearch.invoices.checks.currency import CurrencyCheck
from docsearch.invoices.checks.dates import DateCheck
from docsearch.invoices.checks.line_amount import LineAmountCheck
from docsearch.invoices.checks.rate_sum import RateSumCheck
from docsearch.invoices.checks.tax_code import TaxCodeCheck
from docsearch.invoices.checks.total import TotalCheck
from docsearch.invoices.checks.vat_rate import VatRateCheck
from docsearch.invoices.checks.words import WordsCheck


def builtin_checks() -> tuple[InvoiceCheck, ...]:
    """The eight built-in checks, in the order of the plan table."""
    return (
        TaxCodeCheck(),
        LineAmountCheck(),
        RateSumCheck(),
        TotalCheck(),
        VatRateCheck(),
        DateCheck(),
        WordsCheck(),
        CurrencyCheck(),
    )


def builtin_check_registry() -> InvoiceCheckRegistry:
    """A registry holding the built-in checks in registration order."""
    return InvoiceCheckRegistry(builtin_checks())


__all__ = [
    "CheckContext",
    "InvoiceCheck",
    "InvoiceCheckError",
    "InvoiceCheckRegistry",
    "builtin_check_registry",
    "builtin_checks",
]
