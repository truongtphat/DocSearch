"""The totals wording of ``invoices list``: singular for one, plural for more (M15-T14)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.cli.commands.invoice_list_print import print_list_text, totals_line
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListTotals,
    InvoiceListTotalsReport,
)


def _line(copies: int) -> InvoiceListTotals:
    return InvoiceListTotals(
        currency="VND",
        count=1,
        subtotal=Decimal(90),
        vat_total=Decimal(10),
        total=Decimal(100),
        to_check=0,
        copies=copies,
    )


@pytest.mark.parametrize(
    ("copies", "wording"), [(1, "1 copy (counted once)"), (2, "2 copies (counted once)")]
)
def test_copies_are_worded_in_the_singular_or_the_plural(copies: int, wording: str) -> None:
    assert wording in totals_line(_line(copies))


@pytest.mark.parametrize(
    ("count", "wording"),
    [
        (1, "1 amount without a currency (not added)"),
        (2, "2 amounts without a currency (not added)"),
    ],
)
def test_amounts_without_a_currency_are_worded_in_the_singular_or_the_plural(
    capsys: pytest.CaptureFixture[str], count: int, wording: str
) -> None:
    page = InvoiceListPage(items=(), total=1, offset=0)

    print_list_text(page, InvoiceListTotalsReport(lines=(), without_currency=count))

    assert wording in capsys.readouterr().out.splitlines()
