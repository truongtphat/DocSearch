"""XML bytes of one synthetic e-invoice in the official layout (M13-T02).

Layout (Decree 123/2020, Circular 78/2021): ``HDon`` > ``DLHDon`` (``TTChung``, ``NDHDon``),
``MCCQT``, optional ``DSCKS``. ``XmlLayout`` picks the optional variants: the ``TDiep`` envelope,
a default namespace on the root, and the signing time and signature value. Built with
``xml.etree.ElementTree`` (writing only); the output is UTF-8 with ``\\n`` line ends. Amounts are
written with fixed decimals (VND 0, other currencies 2), quantities without trailing zeros, never
in scientific notation.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary

NAMESPACE: Final = "http://example.invalid/einvoice"
XML_DECLARATION: Final = b'<?xml version="1.0" encoding="UTF-8"?>\n'
PBAN_VERSION: Final = "2.0.0"
INVOICE_TITLE: Final = "Hóa đơn giá trị gia tăng"
PAYMENT_METHOD: Final = "TM/CK"
TAX_AGENT_CODE: Final = "0000000000"
ENVELOPE_TYPE: Final = "200"
RELATED_DAYS_BEFORE: Final = 30
_KIND_CODES: Final = {InvoiceKind.REPLACEMENT: "1", InvoiceKind.ADJUSTMENT: "2"}


@dataclass(frozen=True, slots=True)
class XmlLayout:
    """Optional parts of the XML that are not in the truth.

    Attributes:
        envelope: Wrap the invoice in a ``TDiep`` message (``TTChung`` and ``DLieu``).
        namespace: Put the default namespace on the root element.
        signing_time: Time part of ``SigningTime`` (HH:MM:SS); the date comes from the invoice.
        signature_value: Base64 text of ``SignatureValue``; used only when a signature is present.
    """

    envelope: bool = False
    namespace: bool = False
    signing_time: str = "10:15:00"
    signature_value: str = "AAAA"


def fixed(value: Decimal, places: int) -> str:
    """Plain decimal text with exactly ``places`` digits after the point."""
    return format(value.quantize(Decimal(1).scaleb(-places)), "f")


def plain(value: Decimal) -> str:
    """Plain decimal text without trailing zeros (quantities, exchange rates)."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _sub(parent: ET.Element, tag: str, text: str | None = None) -> ET.Element:
    child = ET.SubElement(parent, tag)
    if text is not None:
        child.text = text
    return child


def _places(currency: str) -> int:
    return 0 if currency == "VND" else 2


def _party(parent: ET.Element, tag: str, party: Party, *, buyer: bool) -> None:
    node = _sub(parent, tag)
    _sub(node, "Ten", party.name)
    if party.tax_code is not None:
        _sub(node, "MST", party.tax_code)
    if party.address is not None:
        _sub(node, "DChi", party.address)
    if buyer and party.buyer_name is not None:
        _sub(node, "HVTNMHang", party.buyer_name)


def _line(parent: ET.Element, item: InvoiceLine, currency: str) -> None:
    node = _sub(parent, "HHDVu")
    _sub(node, "TChat", "3" if item.is_discount_line else "1")
    if item.number is not None:
        _sub(node, "STT", str(item.number))
    _sub(node, "THHDVu", item.name)
    if item.unit is not None:
        _sub(node, "DVTinh", item.unit)
    if item.quantity is not None:
        _sub(node, "SLuong", plain(item.quantity))
    if item.unit_price is not None:
        _sub(node, "DGia", fixed(item.unit_price, _places(currency)))
    if item.discount is not None:
        _sub(node, "STCKhau", fixed(item.discount, _places(currency)))
    if item.amount is not None:
        _sub(node, "ThTien", fixed(item.amount, _places(currency)))
    if item.vat_rate is not None:
        _sub(node, "TSuat", item.vat_rate)


def _summary(parent: ET.Element, item: RateSummary, currency: str) -> None:
    node = _sub(parent, "LTSuat")
    _sub(node, "TSuat", item.vat_rate)
    _sub(node, "ThTien", fixed(item.taxable_amount, _places(currency)))
    if item.vat_amount is not None:
        _sub(node, "TThue", fixed(item.vat_amount, _places(currency)))


def _ttchung(parent: ET.Element, inv: EInvoice) -> None:
    node = _sub(parent, "TTChung")
    _sub(node, "PBan", PBAN_VERSION)
    _sub(node, "THDon", INVOICE_TITLE)
    _sub(node, "KHMSHDon", inv.form)
    _sub(node, "KHHDon", inv.serial)
    _sub(node, "SHDon", inv.number)
    _sub(node, "NLap", inv.issue_date.isoformat())
    _sub(node, "DVTTe", inv.currency)
    if inv.exchange_rate is not None:
        _sub(node, "TGia", plain(inv.exchange_rate))
    _sub(node, "HTTToan", PAYMENT_METHOD)
    _sub(node, "MSTTCGP", TAX_AGENT_CODE)
    if inv.kind is not InvoiceKind.ORIGINAL:
        _related(node, inv)


def _related(parent: ET.Element, inv: EInvoice) -> None:
    form, serial, number = (inv.related_invoice or "").split("|")
    node = _sub(parent, "TTHDLQuan")
    _sub(node, "TCHDon", _KIND_CODES[inv.kind])
    _sub(node, "LHDCLQuan", "1")
    _sub(node, "KHMSHDCLQuan", form)
    _sub(node, "KHHDCLQuan", serial)
    _sub(node, "SHDCLQuan", number)
    related_date = inv.issue_date - timedelta(days=RELATED_DAYS_BEFORE)
    _sub(node, "NLHDCLQuan", related_date.isoformat())


def _body(parent: ET.Element, inv: EInvoice) -> None:
    dlhdon = _sub(parent, "DLHDon")
    dlhdon.set("Id", "data")
    _ttchung(dlhdon, inv)
    ndhdon = _sub(dlhdon, "NDHDon")
    _party(ndhdon, "NBan", inv.seller, buyer=False)
    _party(ndhdon, "NMua", inv.buyer, buyer=True)
    goods = _sub(ndhdon, "DSHHDVu")
    for item in inv.lines:
        _line(goods, item, inv.currency)
    _totals(_sub(ndhdon, "TToan"), inv)


def _totals(parent: ET.Element, inv: EInvoice) -> None:
    places = _places(inv.currency)
    summary = _sub(parent, "THTTLTSuat")
    for rate in inv.rate_summaries:
        _summary(summary, rate, inv.currency)
    if inv.subtotal is not None:
        _sub(parent, "TgTCThue", fixed(inv.subtotal, places))
    if inv.vat_total is not None:
        _sub(parent, "TgTThue", fixed(inv.vat_total, places))
    if inv.discount_total is not None:
        _sub(parent, "TTCKTMai", fixed(inv.discount_total, places))
    _sub(parent, "TgTTTBSo", fixed(inv.total, places))
    if inv.total_in_words is not None:
        _sub(parent, "TgTTTBChu", inv.total_in_words)


def _signature(parent: ET.Element, inv: EInvoice, layout: XmlLayout) -> None:
    signing = inv.signing_date or inv.issue_date
    seller = _sub(_sub(parent, "DSCKS"), "NBan")
    signature = _sub(seller, "Signature")
    _sub(signature, "SignedInfo")
    _sub(signature, "SignatureValue", layout.signature_value)
    properties = _sub(_sub(signature, "Object"), "SignatureProperties")
    prop = _sub(properties, "SignatureProperty")
    _sub(prop, "SigningTime", f"{signing.isoformat()}T{layout.signing_time}")


def _hdon(inv: EInvoice, layout: XmlLayout) -> ET.Element:
    hdon = ET.Element("HDon")
    _body(hdon, inv)
    if inv.tax_authority_code is not None:
        _sub(hdon, "MCCQT", inv.tax_authority_code)
    if inv.signature_present:
        _signature(hdon, inv, layout)
    return hdon


def _root(inv: EInvoice, layout: XmlLayout) -> ET.Element:
    hdon = _hdon(inv, layout)
    if not layout.envelope:
        return hdon
    envelope = ET.Element("TDiep")
    head = _sub(envelope, "TTChung")
    _sub(head, "PBan", PBAN_VERSION)
    _sub(head, "MNGui", "1")
    _sub(head, "MNNhan", "1")
    _sub(head, "MLTDiep", ENVELOPE_TYPE)
    _sub(head, "MTDiep", f"TD{inv.serial}{inv.number}")
    _sub(envelope, "DLieu").append(hdon)
    return envelope


def build_xml_bytes(inv: EInvoice, layout: XmlLayout) -> bytes:
    """The XML bytes of ``inv``: declaration, then the root element, UTF-8, ``\\n`` ends."""
    root = _root(inv, layout)
    if layout.namespace:
        root.set("xmlns", NAMESPACE)
    return XML_DECLARATION + ET.tostring(root, encoding="unicode").encode("utf-8") + b"\n"
