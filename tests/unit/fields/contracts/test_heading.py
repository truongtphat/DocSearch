"""Heading fields of the contract reader (M15-T08): title, number, appendix and signing date."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.document_fields import FieldLevel, ReadField, RecordSource
from docsearch.domain.document_lists import APPENDIX_OF, CONTRACT_NUMBER, SIGNING_DATE, TITLE
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.certainty import COMPETING_VALUES
from docsearch.fields.contracts.context import build_context
from docsearch.fields.contracts.heading import TRAILING_TEXT, read_heading
from docsearch.fields.contracts.scan_repair import OCR_LETTER
from tests.unit.fields.contracts.support import (
    SALE_BODY,
    SALE_HEADER,
    SALE_PARTIES,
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


# M15-T40 step 3: contract numbers on scans. A repaired value is check; the raw passage stays.
def _scan_number(line: str) -> ReadField | None:
    text = f"HỢP ĐỒNG KINH TẾ\n{line}\nBÊN A:"
    return by_name(read_fields(text, source=RecordSource.SCAN), CONTRACT_NUMBER)


@pytest.mark.parametrize(
    ("line", "value", "raw"),
    [
        ("Số: HD.01.AB25/XYZ-1", "HĐ.01.AB25/XYZ-1", "HD.01.AB25/XYZ-1"),
        (
            "Số: HD.01.AB2500/BVDM-01 01234567",
            "HĐ.01.AB2500/BVDM-0101234567",
            "HD.01.AB2500/BVDM-01 01234567",
        ),
        (
            "Số: HD.01.AB2500/B VDM-01 01234567",
            "HĐ.01.AB2500/BVDM-0101234567",
            "HD.01.AB2500/B VDM-01 01234567",
        ),
    ],
)
def test_scan_number_repairs_give_check_with_the_ocr_doubt(line: str, value: str, raw: str) -> None:
    field = _scan_number(line)
    assert field is not None
    assert (field.value, field.raw, field.level) == (value, raw, FieldLevel.CHECK)
    assert OCR_LETTER in field.reasons


def test_scan_number_with_words_after_it_is_cut_as_today() -> None:
    field = _scan_number("Số: 12/3A Nguyễn Trãi")
    assert field is not None
    assert field.value == "12/3A"
    assert TRAILING_TEXT in field.reasons
    assert OCR_LETTER not in field.reasons


def test_scan_number_before_a_year_is_not_joined_with_it() -> None:
    field = _scan_number("Số: 01/HĐMB 2026")
    assert field is not None
    assert field.value == "01/HĐMB"
    assert OCR_LETTER not in field.reasons


def test_text_number_is_read_as_written_with_no_scan_repair() -> None:
    text = "HỢP ĐỒNG KINH TẾ\nSố: HD.01.AB2500/BVDM-01 01234567\nBÊN A:"
    field = by_name(read_fields(text), CONTRACT_NUMBER)
    assert field is not None
    assert field.value == "HD.01.AB2500/BVDM-01"
    assert OCR_LETTER not in field.reasons


# M15-T40 step 3: a second mention of the main contract in the header of a scanned appendix.
_APPENDIX_SCAN: tuple[str, ...] = (
    "PHỤ LỤC SỐ 02 - BẢNG KÊ HÀNG HÓA BỔ SUNG",
    "Phụ lục này là một phần không tách rời của hợp đồng số 15/2026/HDMB-SM, được bổ sung.",
    "Căn cứ hợp đồng số: {second} ký ngày 01/03/2026 giữa hai bên.",
    "Thành phố Ví Dụ, ngày 19 tháng 3 năm 2026.",
    "Điều 1. Danh mục",
)


def _appendix_scan(second: str) -> ReadField | None:
    lines = [line.format(second=second) for line in _APPENDIX_SCAN]
    return by_name(read_fields("\n".join(lines), source=RecordSource.SCAN), APPENDIX_OF)


def test_scanned_appendix_takes_the_mention_with_fewest_repairs() -> None:
    field = _appendix_scan("15/2026/HĐMB-SM")
    assert field is not None
    assert field.value == "15/2026/HĐMB-SM"
    assert OCR_LETTER not in field.reasons
    assert COMPETING_VALUES not in field.reasons


def test_scanned_appendix_with_a_different_second_number_keeps_a_rival() -> None:
    field = _appendix_scan("16/2026/HĐMB-SM")
    assert field is not None
    assert field.level is FieldLevel.CHECK
    assert COMPETING_VALUES in field.reasons


def test_text_appendix_reads_the_first_mention_as_written() -> None:
    lines = [line.format(second="15/2026/HĐMB-SM") for line in _APPENDIX_SCAN]
    field = by_name(read_fields("\n".join(lines)), APPENDIX_OF)
    assert field is not None
    assert field.value == "15/2026/HDMB-SM"


# M15-T40 step 4: a scanned title gets the accents of its fixed phrases; text keeps its words.
def test_scanned_title_gets_the_accents_of_its_fixed_phrases() -> None:
    text = sale_text().replace(TITLE_SALE, "HOP DONG MUA BAN HANG HOA")
    title = by_name(read_fields(text, source=RecordSource.SCAN), TITLE)
    assert title is not None
    assert (title.value, title.level) == ("HỢP ĐỒNG MUA BÁN HÀNG HÓA", FieldLevel.CHECK)
    assert OCR_LETTER in title.reasons
    assert title.raw == "HOP DONG MUA BAN HANG HOA"


def test_text_title_with_the_same_words_is_read_as_written() -> None:
    text = sale_text().replace(TITLE_SALE, "HOP DONG MUA BAN HANG HOA")
    title = by_name(read_fields(text), TITLE)
    assert title is not None
    assert title.value == "HOP DONG MUA BAN HANG HOA"


# M15-T40 step 6: a "Căn cứ" paragraph is no signing line; the "Hôm nay" date goes first.
_BASIS_PARAGRAPH: tuple[str, ...] = (
    "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
    "Số: 12/2026/HĐMB-DEMO",
    "Căn cứ hợp đồng số: 01/HĐ ký",
    "ngày 05 tháng 03 năm 2024 và phụ lục ký ngày 09 tháng 04 năm 2024 giữa",
    "hai bên.",
    "Hôm nay, ngày 20 tháng 5 năm 2025, chúng tôi gồm:",
)


def test_today_date_wins_over_dates_of_a_basis_paragraph() -> None:
    text = "\n".join([*_BASIS_PARAGRAPH, *SALE_PARTIES, *SALE_BODY])
    signed = by_name(read_fields(text), SIGNING_DATE)
    assert signed is not None
    assert signed.value == date(2025, 5, 20)
    assert COMPETING_VALUES not in signed.reasons


def test_a_date_of_a_basis_paragraph_is_not_taken_when_today_is_unreadable() -> None:
    lines = [
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
        "Số: 12/2026/HĐMB-DEMO",
        "Căn cứ Bộ luật Dân sự, các bên thống nhất",
        "ký ngày 05 tháng 03 năm 2024 giữa hai bên.",
        "Hôm nay, ngày 4! tháng . năm 2024, chúng tôi gồm:",
    ]
    text = "\n".join([*lines, *SALE_PARTIES, *SALE_BODY])
    assert by_name(read_fields(text), SIGNING_DATE) is None


@pytest.mark.parametrize(
    "line",
    [
        "Hà Nội, ngày 05 tháng 3 năm 2026",
        "Hợp đồng này được ký ngày 05/03/2026 tại Hà Nội",
    ],
)
def test_a_basis_paragraph_without_a_stop_ends_at_a_place_date_or_this_contract(line: str) -> None:
    lines = ["HỢP ĐỒNG MUA BÁN HÀNG HÓA", "Số: 12/2026/HĐMB-DEMO", "Căn cứ nhu cầu hai bên", line]
    signed = by_name(read_fields("\n".join([*lines, *SALE_PARTIES, *SALE_BODY])), SIGNING_DATE)
    assert signed is not None
    assert signed.value == date(2026, 3, 5)


def test_a_wrapped_basis_line_with_a_comma_and_a_date_is_no_place_date_line() -> None:
    lines = [
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
        "Số: 12/2026/HĐMB-DEMO",
        "Căn cứ hợp đồng khung của",
        "Công ty Demo Hồng, ngày 05 tháng 3 năm 2024 về việc mua bán",
    ]
    text = "\n".join([*lines, *SALE_PARTIES, *SALE_BODY])
    assert by_name(read_fields(text), SIGNING_DATE) is None


def test_a_law_number_of_a_scan_is_no_contract_number() -> None:
    lines = [
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
        "Căn cứ Luật số 11/2005/QH99 của Quốc hội;",
        "Căn cứ hợp đồng số 09/2020/HĐMB;",
    ]
    text = "\n".join([*lines, *SALE_PARTIES, *SALE_BODY])
    assert by_name(read_fields(text, source=RecordSource.SCAN), CONTRACT_NUMBER) is None
