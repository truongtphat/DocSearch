"""Tests for the e-invoice domain objects and their validation (M13-T01)."""

from __future__ import annotations

import dataclasses
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary


def _invoice(**overrides: Any) -> EInvoice:
    values: dict[str, Any] = {
        "form": "1",
        "serial": "C24TAA",
        "number": "00000123",
        "issue_date": date(2024, 3, 15),
        "currency": "VND",
        "seller": Party(name="Công ty TNHH Sao Mai Hư Cấu"),
        "buyer": Party(name="Công ty Hư Cấu Bình Minh"),
        "lines": (),
        "rate_summaries": (),
        "subtotal": Decimal("1000000"),
        "vat_total": Decimal("100000"),
        "discount_total": None,
        "total": Decimal("1100000"),
        "total_in_words": None,
    }
    values.update(overrides)
    return EInvoice(**values)


def test_minimal_invoice() -> None:
    invoice = _invoice()
    assert invoice.number == "00000123"
    assert invoice.kind is InvoiceKind.ORIGINAL
    assert invoice.related_invoice is None
    assert invoice.lines == ()
    assert invoice.signature_present is False
    assert invoice.total == Decimal("1100000")


def test_frozen() -> None:
    invoice = _invoice()
    field = "number"
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(invoice, field, "99")
    line = InvoiceLine(1, "Hàng Hư Cấu", None, None, None, None, None, None)
    summary = RateSummary("10%", Decimal("1"), None)
    party = Party(name="Hư Cấu")
    for obj, attr in ((line, "name"), (summary, "vat_rate"), (party, "name")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(obj, attr, "x")


def test_value_objects_are_slotted() -> None:
    for obj in (
        _invoice(),
        Party(name="Hư Cấu"),
        InvoiceLine(None, "Hàng", None, None, None, None, None, None),
        RateSummary("KCT", Decimal("0"), None),
    ):
        assert not hasattr(obj, "__dict__"), type(obj).__name__


@pytest.mark.parametrize("field", ["form", "serial", "number"])
def test_empty_identity_fields_rejected(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        _invoice(**{field: "   "})
    with pytest.raises(ValueError, match=field):
        _invoice(**{field: ""})


def test_bad_currency_rejected() -> None:
    for currency in ("vnd", "US", "VN1", "USDX", "€UR"):
        with pytest.raises(ValueError, match="currency"):
            _invoice(currency=currency)
    assert _invoice(currency="USD").currency == "USD"


def test_non_finite_decimal_rejected() -> None:
    for bad in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
        for field in ("subtotal", "vat_total", "discount_total", "total", "exchange_rate"):
            with pytest.raises(ValueError, match=field):
                _invoice(**{field: bad})


def test_non_finite_decimal_rejected_in_lines_and_summaries() -> None:
    with pytest.raises(ValueError, match="quantity"):
        InvoiceLine(1, "Hàng", None, Decimal("NaN"), None, None, None, None)
    with pytest.raises(ValueError, match="amount"):
        InvoiceLine(1, "Hàng", None, None, None, None, Decimal("Infinity"), None)
    with pytest.raises(ValueError, match="taxable_amount"):
        RateSummary("10%", Decimal("NaN"), None)
    with pytest.raises(ValueError, match="vat_amount"):
        RateSummary("10%", Decimal("0"), Decimal("Infinity"))


def test_related_invoice_needs_kind() -> None:
    related = "1|C24TAA|00000100"
    with pytest.raises(ValueError, match="related_invoice"):
        _invoice(kind=InvoiceKind.ADJUSTMENT, related_invoice=None)
    with pytest.raises(ValueError, match="related_invoice"):
        _invoice(kind=InvoiceKind.REPLACEMENT, related_invoice=None)
    with pytest.raises(ValueError, match="related_invoice"):
        _invoice(kind=InvoiceKind.ORIGINAL, related_invoice=related)
    adjusted = _invoice(kind=InvoiceKind.ADJUSTMENT, related_invoice=related)
    replaced = _invoice(kind=InvoiceKind.REPLACEMENT, related_invoice=related)
    assert adjusted.related_invoice == related
    assert replaced.kind is InvoiceKind.REPLACEMENT


def test_invoice_kind_values_are_stable() -> None:
    assert [kind.value for kind in InvoiceKind] == ["original", "adjustment", "replacement"]


def test_exchange_rate_positive() -> None:
    for rate in (Decimal("0"), Decimal("-1"), Decimal("-0.0001")):
        with pytest.raises(ValueError, match="exchange_rate"):
            _invoice(currency="USD", exchange_rate=rate)
    rate = Decimal("25450.5")
    assert _invoice(currency="USD", exchange_rate=rate).exchange_rate == rate
    assert _invoice().exchange_rate is None


def test_amounts_keep_exact_decimal_text() -> None:
    invoice = _invoice(total=Decimal("1200000.50"), subtotal=Decimal("1200000.50"))
    assert str(invoice.total) == "1200000.50"
    assert isinstance(invoice.total, Decimal)
    assert str(invoice.subtotal) == "1200000.50"
    line = InvoiceLine(1, "Hàng", "cái", Decimal("3"), Decimal("0.10"), None, Decimal("0.30"), "8%")
    assert str(line.unit_price) == "0.10"
    assert isinstance(line.amount, Decimal)
