"""The contract reader as a whole (M15-T08): claim, record, scans, blank forms, bilingual papers."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from docsearch.domain.document_fields import DocumentRecord, DocumentType, FieldLevel, RecordSource
from docsearch.domain.document_lists import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_NAME,
    PARTY_ROLE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    TITLE,
)
from docsearch.fields.base import RULES_VERSION, DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from tests.unit.fields.contracts.support import (
    SALE_HEADER,
    SALE_PARTIES,
    by_name,
    doc,
    read_fields,
    sale_text,
)


def _registry_record(
    *pages: str, source: RecordSource = RecordSource.TEXT
) -> DocumentRecord | None:
    return DocumentReaderRegistry((ContractReader(),)).read_document(doc(*pages, source=source))


def test_a_sale_contract_is_claimed_and_gives_a_contract_record() -> None:
    record = _registry_record(sale_text())
    assert record is not None
    assert record.doc_type is DocumentType.CONTRACT
    assert record.source is RecordSource.TEXT
    assert record.rules_version == RULES_VERSION
    assert record.get(TITLE) is not None
    assert record.get(PARTY_NAME, 1) is not None


def test_a_letter_is_not_claimed_and_gives_no_record() -> None:
    letter = "Kính gửi: Quý khách.\nCảm ơn Quý khách đã quan tâm đến sản phẩm của chúng tôi."
    assert _registry_record(letter) is None


def test_recognise_says_yes_to_a_contract_and_no_to_a_letter() -> None:
    reader = ContractReader()
    assert reader.recognise(doc(sale_text()))
    assert not reader.recognise(doc("Kính gửi: Quý khách."))


def test_a_contract_with_only_a_title_gives_a_record_with_the_title() -> None:
    text = "HỢP ĐỒNG KHUNG\nHôm nay, các bên gồm:\nĐiều 1. Phạm vi thỏa thuận"
    record = _registry_record(text)
    assert record is not None
    assert [item.read.name for item in record.fields] == [TITLE]


def test_a_blank_form_gives_no_party_no_date_and_no_value() -> None:
    text = "\n".join(
        [
            "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
            "Bên A: ........................................",
            "Bên B: ........................................",
            "Hôm nay, ngày ... tháng ... năm .......",
            "Điều 1. Đối tượng",
            "Tổng giá trị hợp đồng: ........................ đồng.",
        ]
    )
    fields = read_fields(text)
    assert [item.name for item in fields] == [TITLE]


def test_a_bilingual_contract_gives_both_titles_and_the_english_value() -> None:
    text = "\n".join(
        [
            "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
            "SALE AND PURCHASE CONTRACT",
            "Số: 3/2026/HĐMB-DEMO",
            "Thành phố Ví Dụ, ngày 01 tháng 2 năm 2026.",
            "BÊN A:",
            "Công ty TNHH Demo An Bình",
            "BÊN B:",
            "Công ty Cổ phần Demo Sao Mai",
            "Điều 1. Đối tượng",
            "Contract value: USD 12,500.00 (Bằng chữ: Mười hai nghìn năm trăm đô la Mỹ).",
        ]
    )
    fields = read_fields(text)
    title = by_name(fields, TITLE)
    value = by_name(fields, CONTRACT_VALUE)
    currency = by_name(fields, CURRENCY)
    assert title is not None
    assert title.value == "HỢP ĐỒNG MUA BÁN HÀNG HÓA SALE AND PURCHASE CONTRACT"
    assert value is not None
    assert value.value == Decimal("12500.00")
    assert value.level is FieldLevel.SURE
    assert currency is not None
    assert currency.value == "USD"


def test_an_appendix_gives_its_reference_and_no_contract_number() -> None:
    text = "\n".join(
        [
            "PHỤ LỤC SỐ 01 - DANH MỤC HÀNG HÓA",
            "Phụ lục này là một phần của hợp đồng số 3/2026/HĐMB-DEMO.",
            "Thành phố Ví Dụ, ngày 02 tháng 2 năm 2026.",
            "Điều 1. Danh mục",
        ]
    )
    record = _registry_record(text)
    assert record is not None
    assert record.get(CONTRACT_NUMBER) is None
    appendix = record.get(APPENDIX_OF)
    assert appendix is not None
    assert appendix.read.value == "3/2026/HĐMB-DEMO"


def test_every_field_has_a_page_and_a_span_that_holds_its_passage() -> None:
    pages = (sale_text(), "Điều 5. Thanh toán\nBên mua thanh toán trong vòng 30 ngày.")
    record = _registry_record(*pages)
    assert record is not None
    for item in record.fields:
        read = item.read
        assert read.span is not None
        assert pages[read.page - 1][read.span.start : read.span.end] == read.raw


def test_a_scan_without_confirmation_never_gives_a_sure_field() -> None:
    record = _registry_record(sale_text(), source=RecordSource.SCAN)
    assert record is not None
    assert record.fields
    confirmed = [item for item in record.fields if item.read.level is FieldLevel.SURE]
    assert all("cross_checked" in item.read.reasons for item in confirmed)


def test_word_source_is_read_like_text() -> None:
    record = _registry_record(sale_text(), source=RecordSource.WORD)
    assert record is not None
    signed = record.get(SIGNING_DATE)
    assert signed is not None
    assert signed.read.value == date(2026, 3, 5)
    assert signed.read.level is FieldLevel.SURE


def test_fields_come_in_a_fixed_order_with_party_indexes() -> None:
    fields = read_fields(sale_text())
    names = [(item.name, item.index) for item in fields]
    assert names.index((PARTY_ROLE, 0)) < names.index((PARTY_ROLE, 1))
    assert (
        names.index((TITLE, 0)) < names.index((CONTRACT_VALUE, 0)) < names.index((PAYMENT_TERMS, 0))
    )


def test_header_lines_without_a_contract_number_leave_it_out() -> None:
    lines = [line for line in SALE_HEADER if not line.startswith("Số:")]
    text = "\n".join([*lines, *SALE_PARTIES])
    assert by_name(read_fields(text), CONTRACT_NUMBER) is None
