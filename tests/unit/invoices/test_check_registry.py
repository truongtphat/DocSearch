"""Tests of the invoice check registry (M13-T04): order, duplicates, and a fake check added
without editing core code."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import cast

import pytest

from docsearch.domain.invoice import EInvoice, InvoiceFlag, Party, RateSummary
from docsearch.invoices.checks import builtin_check_registry
from docsearch.invoices.checks.base import (
    CheckContext,
    InvoiceCheck,
    InvoiceCheckError,
    InvoiceCheckRegistry,
    flag,
)
from docsearch.invoices.checks.tax_code import TaxCodeCheck
from docsearch.text.tax_code import check_digit

CTX = CheckContext(today=date(2026, 1, 1))
BUILTIN_CODES = (
    "tax_code",
    "line_amount",
    "rate_sum",
    "total",
    "vat_rate",
    "date",
    "words",
    "currency",
)


def _valid_code(prefix: str) -> str:
    """A company tax code with the official check digit, computed here and never stored."""
    digit = check_digit(prefix)
    assert digit is not None, prefix
    return f"{prefix}{digit}"


class FakeCheck:
    """A rule that always fails once, to prove a new rule needs no core edit."""

    code = "fake_rule"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        yield flag(self.code, ("position", "1"))


class WrongCodeCheck:
    code = "wrong_code"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        yield flag("other_code", ("position", "1"))


class BadNameCheck:
    code = "Not Snake"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        yield from ()


class NoMethodCheck:
    code = "no_method"


def _clean_invoice() -> EInvoice:
    seller = Party(name="Công ty Mẫu A", tax_code=_valid_code("010123456"))
    return EInvoice(
        form="1",
        serial="C26TAB",
        number="00000001",
        issue_date=date(2025, 3, 1),
        currency="VND",
        seller=seller,
        buyer=Party(name="Khách lẻ"),
        lines=(),
        rate_summaries=(RateSummary("10%", Decimal("0"), Decimal("0")),),
        subtotal=Decimal("0"),
        vat_total=Decimal("0"),
        discount_total=None,
        total=Decimal("0"),
        total_in_words="không đồng chẵn",
    )


def test_builtin_codes_follow_the_plan_table_order() -> None:
    assert builtin_check_registry().codes() == BUILTIN_CODES


def test_fake_check_adds_its_flag_without_core_edits() -> None:
    registry = builtin_check_registry()
    registry.register(FakeCheck())
    assert registry.codes() == (*BUILTIN_CODES, "fake_rule")
    flags = registry.run(_clean_invoice(), CTX)
    assert flags == (flag("fake_rule", ("position", "1")),)


def test_flags_come_in_registration_order() -> None:
    registry = InvoiceCheckRegistry([FakeCheck(), TaxCodeCheck()])
    bad_seller = replace(
        _clean_invoice(), seller=Party(name="Công ty Mẫu A", tax_code="0101234560")
    )
    flags = registry.run(bad_seller, CTX)
    assert [item.code for item in flags] == ["fake_rule", "tax_code"]


def test_duplicate_code_is_refused() -> None:
    registry = builtin_check_registry()
    with pytest.raises(InvoiceCheckError):
        registry.register(TaxCodeCheck())
    assert registry.codes() == BUILTIN_CODES


def test_invalid_code_is_refused() -> None:
    with pytest.raises(InvoiceCheckError):
        InvoiceCheckRegistry([BadNameCheck()])


def test_missing_check_method_is_refused() -> None:
    with pytest.raises(InvoiceCheckError):
        # Deliberately invalid: the object has no check method, so the registry must refuse it.
        InvoiceCheckRegistry([cast("InvoiceCheck", NoMethodCheck())])


def test_flag_of_another_code_is_refused() -> None:
    registry = InvoiceCheckRegistry([WrongCodeCheck()])
    with pytest.raises(InvoiceCheckError):
        registry.run(_clean_invoice(), CTX)


def test_empty_registry_yields_no_flags() -> None:
    assert InvoiceCheckRegistry().run(_clean_invoice(), CTX) == ()
    assert InvoiceCheckRegistry().codes() == ()
