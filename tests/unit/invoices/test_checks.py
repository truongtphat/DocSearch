"""Tests of the invoice checks (M13-T04): the synthetic set, then one focused test per rule.

The set is generated once per module with the M13-T02 generator. Each file is read with the
product reader (``read_einvoice``); the expected flags come from the truth sidecar.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.invoice import EInvoice, InvoiceLine, Party, RateSummary
from docsearch.invoices.checks import builtin_check_registry
from docsearch.invoices.checks.base import CheckContext, flag
from docsearch.invoices.checks.currency import CurrencyCheck
from docsearch.invoices.checks.dates import DateCheck
from docsearch.invoices.checks.line_amount import LineAmountCheck
from docsearch.invoices.checks.rate_sum import RateSumCheck
from docsearch.invoices.checks.tax_code import TaxCodeCheck
from docsearch.invoices.checks.total import TotalCheck
from docsearch.invoices.checks.vat_rate import VatRateCheck
from docsearch.invoices.checks.words import WordsCheck
from docsearch.invoices.xml_reader import read_einvoice
from docsearch.text.tax_code import check_digit
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth

SEED: Final = 13
BULK_COUNT: Final = 10
TODAY: Final = date(2026, 1, 1)
CTX: Final = CheckContext(today=TODAY)
PERSONAL_CODE: Final = "012345678901"


def _valid_code(prefix: str) -> str:
    """A company tax code with the official check digit, computed here and never stored."""
    digit = check_digit(prefix)
    assert digit is not None, prefix
    return f"{prefix}{digit}"


SELLER_CODE: Final = _valid_code("010123456")
BUYER_CODE: Final = _valid_code("020123457")


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    folder = tmp_path_factory.mktemp("einvoice_set")
    return generate_einvoices(folder, seed=SEED, count=BULK_COUNT)


def _paths(result: EInvoiceSet, *groups: str) -> list[Path]:
    return [result.root / item.path for item in result.files if item.group in groups]


def _invoice_of(path: Path) -> EInvoice:
    invoice = read_einvoice(path).invoice
    assert invoice is not None, path.name
    return invoice


def test_good_invoices_have_no_flags(synthetic: EInvoiceSet) -> None:
    registry = builtin_check_registry()
    paths = _paths(synthetic, "good", "bulk")
    assert len(paths) == 12 + BULK_COUNT
    for path in paths:
        assert registry.run(_invoice_of(path), CTX) == (), path.name


def test_broken_invoices_flag_exactly_their_expected_codes(synthetic: EInvoiceSet) -> None:
    registry = builtin_check_registry()
    paths = _paths(synthetic, "broken")
    assert len(paths) == 10
    for path in paths:
        truth = read_truth(path.parent / f"{path.name}.truth.json")
        flags = registry.run(_invoice_of(path), CTX)
        assert Counter(item.code for item in flags) == Counter(truth.expected_flags), path.name


# --- focused rules on hand-built invoices -------------------------------------------------


def _party(name: str, code: str | None) -> Party:
    return Party(name=name, tax_code=code, address=None)


def _line(
    number: int,
    *,
    quantity: str | None,
    price: str | None,
    amount: str | None,
    rate: str | None = "10%",
    discount: str | None = None,
    discount_line: bool = False,
) -> InvoiceLine:
    return InvoiceLine(
        number=number,
        name="Hàng mẫu",
        unit="Cái",
        quantity=None if quantity is None else Decimal(quantity),
        unit_price=None if price is None else Decimal(price),
        discount=None if discount is None else Decimal(discount),
        amount=None if amount is None else Decimal(amount),
        vat_rate=rate,
        is_discount_line=discount_line,
    )


def _base() -> EInvoice:
    """A VND invoice that passes every rule: one line of 2 x 100 at 10%."""
    return EInvoice(
        form="1",
        serial="C26TAB",
        number="00000001",
        issue_date=date(2025, 3, 1),
        currency="VND",
        seller=_party("Công ty Mẫu A", SELLER_CODE),
        buyer=_party("Công ty Mẫu B", BUYER_CODE),
        lines=(_line(1, quantity="2", price="100", amount="200"),),
        rate_summaries=(RateSummary("10%", Decimal("200"), Decimal("20")),),
        subtotal=Decimal("200"),
        vat_total=Decimal("20"),
        discount_total=None,
        total=Decimal("220"),
        total_in_words="hai trăm hai mươi đồng chẵn",
        signing_date=date(2025, 3, 1),
        signature_present=True,
    )


def test_base_invoice_passes_every_rule() -> None:
    assert builtin_check_registry().run(_base(), CTX) == ()


def test_line_amount_tolerance_is_one_unit() -> None:
    check = LineAmountCheck()
    for amount in ("199", "200", "201"):
        inv = replace(_base(), lines=(_line(1, quantity="2", price="100", amount=amount),))
        assert list(check.check(inv, CTX)) == [], amount
    for amount in ("198", "202"):
        inv = replace(_base(), lines=(_line(1, quantity="2", price="100", amount=amount),))
        expected = [flag("line_amount", ("line", "1"), ("expected", "200"), ("found", amount))]
        assert list(check.check(inv, CTX)) == expected, amount


def test_line_amount_one_flag_per_failing_line_and_skips_incomplete_lines() -> None:
    lines = (
        _line(1, quantity="2", price="100", amount="999"),
        _line(2, quantity="3", price="10", amount="30"),
        _line(3, quantity=None, price="10", amount="999"),
        _line(4, quantity="1", price="5", amount=None),
        _line(5, quantity="2", price="100", amount="999", discount_line=True),
        _line(6, quantity="2", price="100", amount="150", discount="50"),
    )
    inv = replace(_base(), lines=lines)
    flags = list(LineAmountCheck().check(inv, CTX))
    assert [item.values[0] for item in flags] == [("line", "1")]


def test_rate_sum_kct_row_has_no_vat() -> None:
    lines = (_line(1, quantity="1", price="100", amount="100", rate="KCT"),)
    ok = replace(_base(), lines=lines, rate_summaries=(RateSummary("KCT", Decimal("100"), None),))
    assert list(RateSumCheck().check(ok, CTX)) == []
    with_vat = replace(ok, rate_summaries=(RateSummary("KCT", Decimal("100"), Decimal("10")),))
    assert list(RateSumCheck().check(with_vat, CTX)) == [
        flag("rate_sum", ("row", "1"), ("part", "vat"), ("expected", "0"), ("found", "10"))
    ]


def test_rate_sum_row_without_summary_is_flagged_once() -> None:
    lines = (
        _line(1, quantity="1", price="100", amount="100", rate="5%"),
        _line(2, quantity="1", price="100", amount="100", rate="5%"),
    )
    inv = replace(_base(), lines=lines, rate_summaries=())
    flags = list(RateSumCheck().check(inv, CTX))
    assert flags == [flag("rate_sum", ("line", "1"), ("part", "summary"))]


def test_khac_rate_uses_its_own_percentage() -> None:
    lines = (_line(1, quantity="1", price="1000", amount="1000", rate="KHAC:3.5%"),)
    good = replace(
        _base(),
        lines=lines,
        rate_summaries=(RateSummary("KHAC:3.5%", Decimal("1000"), Decimal("35")),),
    )
    assert list(RateSumCheck().check(good, CTX)) == []
    assert list(VatRateCheck().check(good, CTX)) == []
    off = replace(good, rate_summaries=(RateSummary("KHAC:3.5%", Decimal("1000"), Decimal("33")),))
    assert [item.code for item in RateSumCheck().check(off, CTX)] == ["rate_sum"]


def test_discount_reduces_the_base_of_its_rate() -> None:
    lines = (
        _line(1, quantity="1", price="1000", amount="1000"),
        _line(2, quantity=None, price=None, amount="200", discount_line=True),
    )
    net = replace(
        _base(), lines=lines, rate_summaries=(RateSummary("10%", Decimal("800"), Decimal("80")),)
    )
    assert list(RateSumCheck().check(net, CTX)) == []
    gross = replace(net, rate_summaries=(RateSummary("10%", Decimal("1000"), Decimal("100")),))
    assert [item.values for item in RateSumCheck().check(gross, CTX)] == [
        (("row", "1"), ("part", "base"), ("expected", "800"), ("found", "1000"))
    ]


def test_rate_sum_vat_tolerance_is_one_unit() -> None:
    row_off_by_one = RateSummary("10%", Decimal("200"), Decimal("21"))
    row_off_by_two = RateSummary("10%", Decimal("200"), Decimal("22"))
    inv = replace(_base(), rate_summaries=(row_off_by_one,))
    assert list(RateSumCheck().check(inv, CTX)) == []
    inv = replace(_base(), rate_summaries=(row_off_by_two,))
    assert [item.code for item in RateSumCheck().check(inv, CTX)] == ["rate_sum"]


@pytest.mark.parametrize(
    ("subtotal", "vat", "discount", "total", "flagged"),
    [
        ("800", "80", "200", "880", False),
        ("800", "80", "200", "680", False),
        ("800", "80", "200", "881", False),
        ("800", "80", "200", "900", True),
        ("800", "80", None, "880", False),
        ("800", "80", None, "900", True),
    ],
)
def test_total_accepts_both_conventions(
    subtotal: str, vat: str, discount: str | None, total: str, flagged: bool
) -> None:
    inv = replace(
        _base(),
        subtotal=Decimal(subtotal),
        vat_total=Decimal(vat),
        discount_total=None if discount is None else Decimal(discount),
        total=Decimal(total),
    )
    assert bool(list(TotalCheck().check(inv, CTX))) is flagged


def test_tax_codes_seller_required_buyer_optional() -> None:
    check = TaxCodeCheck()
    no_buyer = replace(_base(), buyer=_party("Khách lẻ", None))
    assert list(check.check(no_buyer, CTX)) == []
    personal = replace(_base(), buyer=_party("Trần Thị Hư Cấu", PERSONAL_CODE))
    assert list(check.check(personal, CTX)) == []
    wrong_digit = SELLER_CODE[:9] + str((int(SELLER_CODE[9]) + 1) % 10)
    bad_seller = replace(_base(), seller=_party("Công ty Mẫu A", wrong_digit))
    assert list(check.check(bad_seller, CTX)) == [flag("tax_code", ("party", "seller"))]
    bad_buyer = replace(_base(), buyer=_party("Công ty Mẫu B", wrong_digit))
    assert list(check.check(bad_buyer, CTX)) == [flag("tax_code", ("party", "buyer"))]
    no_seller = replace(_base(), seller=_party("Công ty Mẫu A", None))
    assert list(check.check(no_seller, CTX)) == [flag("tax_code", ("party", "seller"))]


def test_vat_rate_allowed_and_refused_values() -> None:
    lines = tuple(
        _line(number, quantity="1", price="1", amount="1", rate=rate)
        for number, rate in enumerate(["0%", "5%", "8%", "10%", "KCT", "KKKNT", "KHAC:3.5%"], 1)
    )
    ok = replace(_base(), lines=lines, rate_summaries=())
    assert list(VatRateCheck().check(ok, CTX)) == []
    bad = replace(
        _base(),
        lines=(_line(1, quantity="1", price="1", amount="1", rate="7%"),),
        rate_summaries=(RateSummary("KHAC:x%", Decimal("1"), Decimal("0")),),
    )
    assert list(VatRateCheck().check(bad, CTX)) == [
        flag("vat_rate", ("line", "1"), ("count", "1")),
        flag("vat_rate", ("row", "1"), ("count", "1")),
    ]


def test_vat_rate_one_flag_per_distinct_refused_rate() -> None:
    lines = tuple(
        _line(number, quantity="1", price="1", amount="1", rate="7%") for number in (1, 2, 3)
    )
    inv = replace(
        _base(),
        lines=lines,
        rate_summaries=(RateSummary("7%", Decimal("3"), Decimal("0.21")),),
    )
    assert list(VatRateCheck().check(inv, CTX)) == [
        flag("vat_rate", ("line", "1"), ("count", "4")),
    ]


@pytest.mark.parametrize(
    ("issue", "signing", "problem"),
    [
        (date(2026, 1, 2), date(2026, 1, 2), "future"),
        (date(2017, 12, 31), date(2017, 12, 31), "too_old"),
        (date(2025, 3, 2), date(2025, 3, 1), "signed_before_issue"),
    ],
)
def test_date_problems_give_one_flag_each(issue: date, signing: date, problem: str) -> None:
    inv = replace(_base(), issue_date=issue, signing_date=signing)
    assert list(DateCheck().check(inv, CTX)) == [flag("date", ("problem", problem))]


def test_date_boundaries_pass() -> None:
    for issue in (date(2018, 1, 1), TODAY):
        inv = replace(_base(), issue_date=issue, signing_date=issue)
        assert list(DateCheck().check(inv, CTX)) == [], issue


def test_words_vnd() -> None:
    check = WordsCheck()
    assert list(check.check(_base(), CTX)) == []
    spoken = replace(
        _base(), total=Decimal("1200000"), total_in_words="Một triệu hai trăm nghìn đồng chẵn"
    )
    assert list(check.check(spoken, CTX)) == []
    off = replace(spoken, total=Decimal("1200001"))
    assert list(check.check(off, CTX)) == [
        flag("words", ("expected", "1200001"), ("found", "1200000"))
    ]
    unreadable = replace(_base(), total_in_words="không rõ")
    assert list(check.check(unreadable, CTX)) == [
        flag("words", ("expected", "220"), ("found", "none"))
    ]
    missing = replace(_base(), total_in_words=None)
    assert list(check.check(missing, CTX)) == []


def test_words_usd_with_cents() -> None:
    check = WordsCheck()
    usd = replace(_base(), currency="USD", exchange_rate=Decimal("25000"), total=Decimal("1234.56"))
    words = "một nghìn hai trăm ba mươi tư đô la Mỹ năm mươi sáu xu"
    assert list(check.check(replace(usd, total_in_words=words), CTX)) == []
    no_cents = "một nghìn hai trăm ba mươi tư đô la Mỹ"
    assert list(check.check(replace(usd, total_in_words=no_cents), CTX)) == []
    wrong_cents = "một nghìn hai trăm ba mươi tư đô la Mỹ năm mươi xu"
    assert list(check.check(replace(usd, total_in_words=wrong_cents), CTX)) == [
        flag("words", ("expected", "123456"), ("found", "123450"))
    ]
    wrong_whole = "một nghìn hai trăm ba mươi lăm đô la Mỹ"
    assert [item.code for item in check.check(replace(usd, total_in_words=wrong_whole), CTX)] == [
        "words"
    ]


def test_currency_needs_an_exchange_rate_outside_vnd() -> None:
    usd_no_rate = replace(_base(), currency="USD", exchange_rate=None)
    assert list(CurrencyCheck().check(usd_no_rate, CTX)) == [flag("currency", ("currency", "USD"))]
    usd_rate = replace(usd_no_rate, exchange_rate=Decimal("25000"))
    assert list(CurrencyCheck().check(usd_rate, CTX)) == []
    assert list(CurrencyCheck().check(_base(), CTX)) == []
