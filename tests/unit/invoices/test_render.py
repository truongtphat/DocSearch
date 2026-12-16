"""Tests for e-invoice text rendering and EInvoiceExtractor (M13-T06)."""

from __future__ import annotations

import unicodedata
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.invoice import EInvoice, InvoiceLine, Party, RateSummary
from docsearch.domain.models import ExtractedPage
from docsearch.invoices.extractor import EInvoiceExtractor
from docsearch.invoices.render import format_amount, render_text
from docsearch_testkit.einvoice_gen import generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth
from docsearch_testkit.einvoice_xml import XmlLayout, build_xml_bytes

SIGNATURE_MARKER = "U0lHTkFUVVJFX1RFU1RfTUFSS0VSX1hZWg=="


def _sample_invoice() -> EInvoice:
    return EInvoice(
        form="1",
        serial="C26TAA",
        number="0000456",
        issue_date=date(2026, 3, 15),
        currency="VND",
        seller=Party("Công ty TNHH Mặt Trời Ảo", "9900000001", "10 Đường Mẫu"),
        buyer=Party("Công ty Cổ phần Sông Xanh", "9900000002", "20 Phố Giả"),
        lines=(
            InvoiceLine(
                number=1,
                name="Giấy in văn phòng",
                unit="Thùng",
                quantity=Decimal("10"),
                unit_price=Decimal("2399600"),
                discount=None,
                amount=Decimal("23996000"),
                vat_rate="10%",
            ),
        ),
        rate_summaries=(RateSummary("10%", Decimal("23996000"), Decimal("2399600")),),
        subtotal=Decimal("23996000"),
        vat_total=Decimal("2399600"),
        discount_total=None,
        total=Decimal("26395600"),
        total_in_words="Hai mươi sáu triệu ba trăm chín mươi lăm nghìn sáu trăm đồng",
        signing_date=date(2026, 3, 15),
        signature_present=True,
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("26395600"), "26.395.600"),
        (Decimal("0"), "0"),
        (Decimal("1234.50"), "1.234,5"),
        (Decimal("-1500"), "-1.500"),
    ],
)
def test_format_amount_vietnamese_separators(value: Decimal, expected: str) -> None:
    assert format_amount(value) == expected


def test_render_text_contains_searchable_facts_and_is_nfc() -> None:
    invoice = _sample_invoice()
    text = render_text(invoice)

    assert unicodedata.is_normalized("NFC", text)
    assert "Hóa đơn điện tử" in text
    assert "Ký hiệu mẫu số 1 · Ký hiệu C26TAA · Số 0000456" in text
    assert "Ngày 15/03/2026" in text
    assert "Bên bán: Công ty TNHH Mặt Trời Ảo · MST 9900000001" in text
    assert "Bên mua: Công ty Cổ phần Sông Xanh · MST 9900000002" in text
    assert "1. Giấy in văn phòng · 10 Thùng \u00d7 2.399.600 = 23.996.000 · 10%" in text
    assert "Cộng tiền hàng 23.996.000" in text
    assert "Thuế GTGT 2.399.600" in text
    assert "Tổng cộng 26.395.600 VND" in text
    assert invoice.total_in_words is not None
    assert invoice.total_in_words in text


def test_render_text_excludes_signature_bytes(tmp_path: Path) -> None:
    invoice = _sample_invoice()
    xml_path = tmp_path / "signed.xml"
    xml_path.write_bytes(build_xml_bytes(invoice, XmlLayout(signature_value=SIGNATURE_MARKER)))

    pages = list(EInvoiceExtractor().iter_pages(xml_path))

    assert pages == [ExtractedPage(number=1, text=render_text(invoice), source=TextSource.TEXT)]
    assert pages[0].text is not None
    assert SIGNATURE_MARKER not in pages[0].text
    assert "DSCKS" not in pages[0].text
    assert "SignatureValue" not in pages[0].text


def test_extractor_protocol_and_non_invoice_error(tmp_path: Path) -> None:
    extractor = EInvoiceExtractor()
    assert extractor.kind is FileKind.EINVOICE
    assert extractor.unit_label == "page"
    assert extractor.can_handle(tmp_path / "a.xml", FileKind.EINVOICE) is True
    assert extractor.can_handle(tmp_path / "a.xml", FileKind.OTHER_XML) is False

    catalog = tmp_path / "catalog.xml"
    catalog.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?><Catalog><Item/></Catalog>\n')
    with pytest.raises(EInvoiceInvalidError, match="not_invoice"):
        list(extractor.iter_pages(catalog))


def test_render_synthetic_good_invoice_matches_truth(tmp_path: Path) -> None:
    einvoices = generate_einvoices(tmp_path, seed=13)
    xml_path = einvoices.root / "good" / "good_01_single_rate.xml"
    truth = read_truth(xml_path.with_name(f"{xml_path.name}.truth.json")).invoice
    assert truth is not None

    text = render_text(truth)

    assert truth.number in text
    assert truth.serial in text
    assert truth.seller.name in text
    assert truth.seller.tax_code is not None
    assert truth.seller.tax_code in text
    assert format_amount(truth.total) in text
