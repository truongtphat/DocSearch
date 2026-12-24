"""Checks of an invoice read from a PDF or a scan (M15-T29): a rule runs only with its values.
there, and gives the flags of the M13 rule for the same values. Every name and number is invented;
the tax codes come from the testkit (one with a correct check digit, one with a wrong one).
"""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from docsearch.domain.invoice import EInvoice, InvoiceFlag, Party
from docsearch.invoices.checks import CheckContext, builtin_check_registry
from docsearch.invoices.checks.partial import ReadInvoice, check_read_invoice
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.einvoice_build import tax_code
from docsearch_testkit.invoice_content import failing_tax_code

CTX = CheckContext(today=date(2026, 12, 25))
VALID = tax_code(random.Random(7))
FAILING = failing_tax_code(random.Random(7))
WORDS_1100 = "Một nghìn một trăm đồng chẵn"


def _full(**changes: object) -> EInvoice:
    """A consistent invoice in VND: 1000 + 100 = 1100, valid tax codes, words that agree."""
    base = EInvoice(
        form="1",
        serial="C24TAA",
        number="77",
        issue_date=date(2026, 3, 1),
        currency="VND",
        seller=Party(name="Công ty Mẫu Một", tax_code=VALID),
        buyer=Party(name="Khách hàng Hai", tax_code=VALID),
        lines=(),
        rate_summaries=(),
        subtotal=Decimal("1000"),
        vat_total=Decimal("100"),
        discount_total=None,
        total=Decimal("1100"),
        total_in_words=WORDS_1100,
    )
    return replace(base, **changes)


def _read_of(invoice: EInvoice) -> ReadInvoice:
    """What a reader would give for the values of ``invoice``: every value there and settled."""
    return ReadInvoice(
        seller_tax_code=invoice.seller.tax_code,
        buyer_tax_code=invoice.buyer.tax_code,
        issue_date=invoice.issue_date,
        currency=invoice.currency,
        subtotal=invoice.subtotal,
        vat_total=invoice.vat_total,
        total=invoice.total,
        total_in_words=invoice.total_in_words,
    )


def _m13(invoice: EInvoice, code: str) -> tuple[InvoiceFlag, ...]:
    return tuple(item for item in builtin_check_registry().run(invoice, CTX) if item.code == code)


def _partial(read: ReadInvoice, code: str) -> tuple[InvoiceFlag, ...]:
    return tuple(item for item in check_read_invoice(read, CTX) if item.code == code)


def test_the_test_tax_codes_have_the_checksum_they_are_meant_to_have() -> None:
    assert is_valid_tax_code(VALID)
    assert not is_valid_tax_code(FAILING)


def test_consistent_values_give_no_flag() -> None:
    assert check_read_invoice(_read_of(_full()), CTX) == ()


def test_nothing_read_gives_no_flag() -> None:
    assert check_read_invoice(ReadInvoice(), CTX) == ()


@pytest.mark.parametrize(
    ("code", "changes"),
    [
        ("tax_code", {"seller": Party(name="Công ty Mẫu Một", tax_code=FAILING)}),
        ("total", {"total": Decimal("1300")}),
        ("date", {"issue_date": date(2027, 1, 1)}),
        ("date", {"issue_date": date(2017, 12, 31)}),
        ("words", {"total_in_words": "Một nghìn đồng chẵn"}),
    ],
)
def test_a_rule_gives_the_m13_flags_for_the_same_values(
    code: str, changes: dict[str, object]
) -> None:
    invoice = _full(**changes)
    expected = _m13(invoice, code)
    assert expected, "the case must fail the M13 rule"
    assert _partial(_read_of(invoice), code) == expected


def test_a_missing_seller_code_gives_no_flag_but_a_failing_buyer_code_does() -> None:
    read = ReadInvoice(seller_tax_code=None, buyer_tax_code=FAILING)
    assert [item.values for item in _partial(read, "tax_code")] == [(("party", "buyer"),)]


def test_a_failing_seller_code_is_flagged_and_a_missing_buyer_code_is_not() -> None:
    read = ReadInvoice(seller_tax_code=FAILING, buyer_tax_code=None)
    assert [item.values for item in _partial(read, "tax_code")] == [(("party", "seller"),)]


def test_tax_code_runs_on_the_buyer_code_alone() -> None:
    assert check_read_invoice(ReadInvoice(buyer_tax_code=VALID), CTX) == ()
    assert check_read_invoice(ReadInvoice(seller_tax_code=None, buyer_tax_code=None), CTX) == ()


@pytest.mark.parametrize("missing", ["subtotal", "vat_total", "total", "currency"])
def test_total_needs_subtotal_vat_total_and_currency(missing: str) -> None:
    read = _read_of(_full(total=Decimal("1300")))
    assert _partial(read, "total") != ()
    assert _partial(replace(read, **{missing: None}), "total") == ()


@pytest.mark.parametrize("total", [Decimal("1000"), Decimal("1"), Decimal("0")])
def test_a_total_lower_than_the_sum_is_never_flagged(total: Decimal) -> None:
    read = _read_of(_full(total=total, total_in_words=None))
    assert _partial(read, "total") == ()
    assert _m13(_full(total=total, total_in_words=None), "total") != ()


def test_a_total_one_unit_higher_passes_and_two_units_higher_is_flagged() -> None:
    higher_by_one = _read_of(_full(total=Decimal("1101"), total_in_words=None))
    higher_by_two = _read_of(_full(total=Decimal("1102"), total_in_words=None))
    assert _partial(higher_by_one, "total") == ()
    flagged = _partial(higher_by_two, "total")
    assert flagged == _m13(_full(total=Decimal("1102"), total_in_words=None), "total")
    assert flagged[0].values == (("expected", "1100"), ("found", "1102"))


def test_a_foreign_total_counts_in_cents() -> None:
    def foreign(total: str) -> ReadInvoice:
        return ReadInvoice(
            subtotal=Decimal("10.00"),
            vat_total=Decimal("1.00"),
            total=Decimal(total),
            currency="USD",
        )

    assert _partial(foreign("11.01"), "total") == ()
    assert _partial(foreign("11.02"), "total") != ()


def test_date_rule_needs_the_issue_date() -> None:
    future = ReadInvoice(issue_date=date(2027, 1, 1), seller_tax_code=VALID)
    assert _partial(future, "date") != ()
    assert _partial(replace(future, issue_date=None), "date") == ()


@pytest.mark.parametrize("missing", ["total_in_words", "total", "currency"])
def test_words_need_words_total_and_currency(missing: str) -> None:
    read = _read_of(_full(total=Decimal("1300")))
    assert _partial(read, "words") != ()
    assert _partial(replace(read, **{missing: None}), "words") == ()


def test_words_that_agree_give_no_flag() -> None:
    assert _partial(_read_of(_full()), "words") == ()


def test_rules_that_read_no_values_never_run() -> None:
    read = ReadInvoice(currency="USD", subtotal=Decimal("10"), vat_total=Decimal("1"))
    assert _m13(_full(currency="USD", exchange_rate=None), "currency") != ()
    assert _partial(read, "currency") == ()
    assert _partial(read, "vat_rate") == ()
    assert _partial(read, "rate_sum") == ()
    assert _partial(read, "line_amount") == ()
