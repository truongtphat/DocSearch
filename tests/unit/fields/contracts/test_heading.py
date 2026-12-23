"""Heading fields of the contract reader (M15-T08): title, number, appendix and signing date."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.document_fields import FieldLevel, ReadField, RecordSource
from docsearch.domain.document_lists import APPENDIX_OF, CONTRACT_NUMBER, SIGNING_DATE, TITLE
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.contracts.context import build_context
from docsearch.fields.contracts.heading import read_heading
from tests.unit.fields.contracts.support import (
    SALE_HEADER,
    TITLE_SALE,
    by_name,
    doc,
    read_fields,
    sale_text,
)


def _heading(*pages: str, source: RecordSource = RecordSource.TEXT) -> list[ReadField]:
    return read_heading(build_context(doc(*pages, source=source)))


def test_title_is_the_title_block_without_letterhead_or_number_line() -> None:
    title = by_name(read_fields(sale_text()), TITLE)
    assert title is not None
    assert title.value == TITLE_SALE
    assert title.level is FieldLevel.SURE


def test_title_joins_its_lines_and_leaves_out_a_number_line() -> None:
    text = "CÔNG TY DEMO\nHỢP ĐỒNG DỊCH VỤ\nNGHIỆM THU\nHợp đồng số: 5/2026/HĐDV\nBên A: X"
    title = by_name(_heading(text), TITLE)
    assert title is not None
    assert title.value == "HỢP ĐỒNG DỊCH VỤ NGHIỆM THU"
    assert title.raw == "HỢP ĐỒNG DỊCH VỤ\nNGHIỆM THU"


def test_contract_number_is_the_labelled_number_of_the_header() -> None:
    number = by_name(read_fields(sale_text()), CONTRACT_NUMBER)
    assert number is not None
    assert number.value == "12/2026/HĐMB-DEMO"
    assert number.raw == "12/2026/HĐMB-DEMO"


def test_law_number_in_the_preamble_is_not_the_contract_number() -> None:
    text = sale_text("Căn cứ Luật số 91/2015/QH13 và Nghị định số 20/2024/NĐ-CP.")
    number = by_name(read_fields(text), CONTRACT_NUMBER)
    assert number is not None
    assert number.value == "12/2026/HĐMB-DEMO"


def test_contract_number_is_absent_when_no_header_number_has_a_year() -> None:
    lines = [line for line in SALE_HEADER if not line.startswith("Số:")]
    text = "\n".join([*lines, "BÊN A:", "Công ty Demo", "Số 12/5 Đường Ví Dụ"])
    assert by_name(read_fields(text), CONTRACT_NUMBER) is None


def test_appendix_has_no_contract_number_and_names_the_main_contract() -> None:
    text = "\n".join(
        [
            "PHỤ LỤC SỐ 02 - BẢNG KÊ HÀNG HÓA BỔ SUNG",
            "Phụ lục này là một phần không tách rời của hợp đồng số 15/2026/HĐMB-SM, "
            "được bổ sung theo thỏa thuận của các bên.",
            "Thành phố Ví Dụ, ngày 19 tháng 3 năm 2026.",
            "Điều 1. Danh mục",
        ]
    )
    fields = read_fields(text)
    assert by_name(fields, CONTRACT_NUMBER) is None
    appendix = by_name(fields, APPENDIX_OF)
    assert appendix is not None
    assert appendix.value == "15/2026/HĐMB-SM"
    assert appendix.level is FieldLevel.SURE


def test_signing_date_is_the_place_and_date_line() -> None:
    signed = by_name(read_fields(sale_text()), SIGNING_DATE)
    assert signed is not None
    assert signed.value == date(2026, 3, 5)
    assert signed.raw == "ngày 05 tháng 3 năm 2026"


def test_signing_date_is_not_a_birth_id_licence_or_contract_date() -> None:
    text = sale_text(
        "Ông Demo sinh ngày 01/02/1980, CCCD cấp ngày 05/05/2015.",
        "Giấy phép kinh doanh số 9 cấp ngày 01/01/2010.",
        "Căn cứ Hợp đồng số 9/2025/HĐ ký ngày 02/02/2025 giữa các bên.",
    )
    signed = by_name(read_fields(text), SIGNING_DATE)
    assert signed is not None
    assert signed.value == date(2026, 3, 5)


def test_a_date_without_a_signing_phrase_is_no_signing_date() -> None:
    text = "HỢP ĐỒNG DEMO\nĐiều 1. Phạm vi\nNgày 05/03/2026 là một ngày thường."
    assert by_name(read_fields(text), SIGNING_DATE) is None


def test_second_signing_line_with_the_same_date_confirms_the_first() -> None:
    text = sale_text("Hôm nay, ngày 05 tháng 3 năm 2026, hai bên gồm:")
    signed = by_name(read_fields(text), SIGNING_DATE)
    assert signed is not None
    assert signed.level is FieldLevel.SURE
    assert "cross_checked" in signed.reasons


def test_signing_date_after_the_first_article_is_not_read() -> None:
    text = "HỢP ĐỒNG DEMO\nSố: 1/2026/HĐ\nĐiều 1. Phạm vi\nKý ngày 05/03/2026 tại đây."
    assert by_name(read_fields(text), SIGNING_DATE) is None


def test_heading_fields_carry_page_and_span_of_their_passage() -> None:
    pages = (sale_text(), "Điều 9. Hiệu lực\nHợp đồng có hiệu lực kể từ ngày ký.")
    for field in _heading(*pages):
        page_text = doc(*pages).pages[field.page - 1].text
        assert field.span is not None
        assert page_text[field.span.start : field.span.end] == field.raw


def test_a_single_title_line_gives_the_title_alone() -> None:
    page = PageText(number=1, text="HỢP ĐỒNG KHUNG")
    fields = read_heading(build_context(DocumentText(RecordSource.TEXT, (page,))))
    assert [item.name for item in fields] == [TITLE]


@pytest.mark.parametrize(
    "number", ["01/HĐKT", "12-24/HĐMB", "HD.25.0012/DEMO-1", "05/2026/HĐDV-DEMO", "07 / HĐ-DEMO"]
)
def test_common_number_forms_are_read_and_sure(number: str) -> None:
    field = by_name(read_fields(f"HỢP ĐỒNG KINH TẾ\nSố: {number}\nBÊN A:"), CONTRACT_NUMBER)
    assert field is not None
    assert (field.value, field.level) == (number, FieldLevel.SURE)


@pytest.mark.parametrize("number", ["……/2026/HĐMB", "...../HĐKT-01", "12", "____/HĐ1", "2026"])
def test_a_blank_or_bare_number_is_not_read(number: str) -> None:
    fields = read_fields(f"HỢP ĐỒNG KINH TẾ\nSố: {number}\nBÊN A:")
    assert by_name(fields, CONTRACT_NUMBER) is None


def test_words_after_the_number_make_it_to_check() -> None:
    fields = read_fields("HỢP ĐỒNG KINH TẾ\nSố: 12/3A Đường Ví Dụ\nBÊN A:")
    field = by_name(fields, CONTRACT_NUMBER)
    assert field is not None
    assert field.level is FieldLevel.CHECK


def test_today_line_that_names_a_supplier_is_still_the_signing_date() -> None:
    line = "Hôm nay, ngày 05 tháng 3 năm 2026, tại trụ sở bên cung cấp, chúng tôi gồm:"
    field = by_name(read_fields(f"HỢP ĐỒNG KINH TẾ\n{line}"), SIGNING_DATE)
    assert field is not None
