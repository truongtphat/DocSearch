"""Vietnamese e-invoice (hóa đơn điện tử) domain objects (M13-T01, D-085).

Every value is copied from the e-invoice XML exactly as it is written. Nothing here is
computed, rounded or re-checked: arithmetic checks belong to the invoice checks (M13-T04).
Amounts are always ``Decimal``, never ``float``. ``__post_init__`` only validates.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

_CURRENCY_RE = re.compile(r"[A-Z]{3}")


class InvoiceKind(StrEnum):
    """Kind of an e-invoice. Stored in the database: never rename a value."""

    ORIGINAL = "original"
    ADJUSTMENT = "adjustment"
    REPLACEMENT = "replacement"


def _non_empty(field_name: str, value: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} must not be empty")


def _finite(field_name: str, value: Decimal | None) -> None:
    if value is not None and not value.is_finite():
        raise ValueError(f"{field_name} must be a finite number")


@dataclass(frozen=True, slots=True)
class Party:
    """A seller or buyer as written in the invoice.

    Attributes:
        name: Organisation or person name (NBan/Ten, NMua/Ten).
        tax_code: Raw text as written: a tax code (MST) or a 12-digit personal ID.
        address: Address as written.
        buyer_name: Person's name (HVTNMHang), buyer side only.
    """

    name: str
    tax_code: str | None = None
    address: str | None = None
    buyer_name: str | None = None


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    """One line of the item table (DSHHDVu/HHDVu).

    Attributes:
        number: Line number (STT), when written.
        name: Item name (THHDVu).
        unit: Unit name (DVTinh).
        quantity: Quantity (SLuong).
        unit_price: Unit price (DGia).
        discount: Discount amount (STCKhau).
        amount: Line amount before VAT (ThTien).
        vat_rate: VAT rate as written, e.g. "10%", "8%", "0%", "KCT", "KKKNT", "KHAC:3.5%".
        is_discount_line: True when the line is a commercial discount (TChat = 3).
    """

    number: int | None
    name: str
    unit: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    discount: Decimal | None
    amount: Decimal | None
    vat_rate: str | None
    is_discount_line: bool = False

    def __post_init__(self) -> None:
        _finite("quantity", self.quantity)
        _finite("unit_price", self.unit_price)
        _finite("discount", self.discount)
        _finite("amount", self.amount)


@dataclass(frozen=True, slots=True)
class RateSummary:
    """One VAT-rate row of the tax summary (THTTLTSuat / LTSuat).

    Attributes:
        vat_rate: VAT rate as written.
        taxable_amount: Taxable base for this rate (ThTien).
        vat_amount: VAT for this rate (TThue); None for KCT and KKKNT.
    """

    vat_rate: str
    taxable_amount: Decimal
    vat_amount: Decimal | None

    def __post_init__(self) -> None:
        _finite("taxable_amount", self.taxable_amount)
        _finite("vat_amount", self.vat_amount)


@dataclass(frozen=True, slots=True)
class EInvoice:
    """One e-invoice as read from its XML.

    Attributes:
        form: Invoice form number (KHMSHDon), e.g. "1".
        serial: Invoice serial (KHHDon), e.g. "C24TAA".
        number: Invoice number (SHDon), kept as text because leading zeros matter.
        issue_date: Issue date (NLap).
        currency: ISO-style currency code (DVTTe), e.g. "VND".
        seller: The seller (NBan).
        buyer: The buyer (NMua).
        lines: Item lines in document order.
        rate_summaries: Tax summary rows, one per VAT rate.
        subtotal: Total before VAT (TgTCThue).
        vat_total: Total VAT (TgTThue).
        discount_total: Total commercial discount (TTCKTMai).
        total: Total payable (TgTTTBSo).
        total_in_words: Total in words as written (TgTTTBChu).
        exchange_rate: Exchange rate for a foreign-currency invoice (TGia).
        signing_date: Date part of the signing time (DSCKS); not verified.
        tax_authority_code: Tax authority code (MCCQT).
        signature_present: True when a signature block exists; not verified.
        kind: Original, adjustment or replacement.
        related_invoice: "form|serial|number" of the adjusted or replaced invoice.
    """

    form: str
    serial: str
    number: str
    issue_date: date
    currency: str
    seller: Party
    buyer: Party
    lines: tuple[InvoiceLine, ...]
    rate_summaries: tuple[RateSummary, ...]
    subtotal: Decimal | None
    vat_total: Decimal | None
    discount_total: Decimal | None
    total: Decimal
    total_in_words: str | None
    exchange_rate: Decimal | None = None
    signing_date: date | None = None
    tax_authority_code: str | None = None
    signature_present: bool = False
    kind: InvoiceKind = InvoiceKind.ORIGINAL
    related_invoice: str | None = None

    def __post_init__(self) -> None:
        _non_empty("form", self.form)
        _non_empty("serial", self.serial)
        _non_empty("number", self.number)
        if _CURRENCY_RE.fullmatch(self.currency) is None:
            raise ValueError("currency must be three upper-case ASCII letters")
        _finite("subtotal", self.subtotal)
        _finite("vat_total", self.vat_total)
        _finite("discount_total", self.discount_total)
        _finite("total", self.total)
        _finite("exchange_rate", self.exchange_rate)
        if self.exchange_rate is not None and self.exchange_rate <= 0:
            raise ValueError("exchange_rate must be greater than zero")
        if (self.kind is InvoiceKind.ORIGINAL) != (self.related_invoice is None):
            raise ValueError("related_invoice is set only for adjustments and replacements")
