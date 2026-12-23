"""Is this a contract? Hand-made cases, one per rule of the type decision (M15-T04)."""

from __future__ import annotations

from typing import Final

import pytest

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.doc_type import is_contract

# Hand-made cases, one per rule. Names are fictional.
SIGNS: Final = (
    "Số: 12/2026/HĐ-VD\n"
    "Hôm nay, ngày 05 tháng 03 năm 2026, tại Hà Nội, hai bên gồm:\n"
    "BÊN A:\nCông ty Sao Mai\n"
    "BÊN B:\nCông ty Hoa Lam\n"
    "Điều 1. Đối tượng hợp đồng\n"
    "Các bên thống nhất các nội dung sau đây.\n"
)


def _doc(*pages: str) -> DocumentText:
    return DocumentText(
        source=RecordSource.TEXT,
        pages=tuple(PageText(number=i, text=text) for i, text in enumerate(pages, start=1)),
    )


@pytest.mark.parametrize(
    "title",
    [
        "BIÊN BẢN NGHIỆM THU HỢP ĐỒNG",  # minutes about a contract
        "ĐỀ NGHỊ THANH TOÁN HỢP ĐỒNG",  # payment request about a contract
        "CÔNG VĂN\nVề việc hợp đồng số 12/2026",  # letter about a contract
        "(HỢP ĐỒNG MUA BÁN)",  # a reference in brackets
        "THEO HỢP ĐỒNG MUA BÁN SỐ 12",  # a reference with "theo" before it
        "CĂN CỨ HỢP ĐỒNG MUA BÁN",  # a reference with "căn cứ" before it
    ],
)
def test_a_title_about_a_contract_is_not_a_contract(title: str) -> None:
    assert not is_contract(_doc(f"{title}\n{SIGNS}"))


def test_contract_word_only_in_the_body_is_not_a_contract() -> None:
    body = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\nCăn cứ hợp đồng số 12/2026, các bên thỏa thuận.\n"
    assert not is_contract(_doc(body + SIGNS))


def test_contract_title_without_a_supporting_sign_is_not_a_contract() -> None:
    assert not is_contract(_doc("HỢP ĐỒNG MUA BÁN\nCác bên thống nhất nội dung sau đây.\n"))


def test_one_sign_alone_is_not_enough() -> None:
    assert not is_contract(_doc("HỢP ĐỒNG MUA BÁN\nSố: 12/2026/HĐ-VD\n"))


def test_contract_title_with_two_signs_is_a_contract() -> None:
    assert is_contract(_doc(f"HỢP ĐỒNG MUA BÁN HÀNG HÓA\n{SIGNS}"))


def test_appendix_that_refers_to_a_contract_is_a_contract() -> None:
    appendix = (
        "PHỤ LỤC SỐ 01\n"
        "Phụ lục này là một phần không tách rời của hợp đồng số 12/2026/HĐ-VD.\n"
        "Danh mục hàng hóa kèm theo.\n"
    )
    assert is_contract(_doc(appendix))


def test_appendix_without_a_reference_is_not_a_contract() -> None:
    appendix = "PHỤ LỤC SỐ 01\nDanh mục hàng hóa kèm theo.\nĐiều 1. Hàng hóa\n"
    assert not is_contract(_doc(appendix))


def test_bilingual_title_with_the_contract_word_at_the_start() -> None:
    assert is_contract(_doc(f"CONTRACT FOR SALE OF GOODS\nHỢP ĐỒNG MUA BÁN\n{SIGNS}"))


def test_bilingual_title_with_the_contract_word_after_a_line_break() -> None:
    assert is_contract(_doc(f"MUA BÁN HÀNG HÓA\nCONTRACT OF SALE\n{SIGNS}"))


def test_empty_document_is_not_a_contract() -> None:
    assert not is_contract(DocumentText(source=RecordSource.TEXT, pages=()))
    assert not is_contract(_doc(""))


def test_title_pushed_down_by_a_company_letterhead_is_found() -> None:
    letterhead = (
        "CÔNG TY TNHH SAO MAI\nĐịa chỉ: Đường Ví Dụ 1\n----------\nHỢP ĐỒNG MUA BÁN HÀNG HÓA\n"
    )
    assert is_contract(_doc(f"{letterhead}{SIGNS}"))


def test_a_scan_with_no_text_is_not_a_contract() -> None:
    blank = DocumentText(source=RecordSource.SCAN, pages=(PageText(1, ""), PageText(2, "")))
    assert not is_contract(blank)


CONTRACT_TITLE: Final = "HỢP ĐỒNG MUA BÁN HÀNG HÓA"


def test_scan_specks_above_the_title_are_skipped() -> None:
    assert is_contract(_doc(f".\n|\n- 1 -\n{CONTRACT_TITLE}\n{SIGNS}"))


def test_misread_national_header_is_skipped() -> None:
    misread = "C0NG HOA XA HOl CHU NGHlA VlET NAM\nDoc lap - Tu do - Hanh phuc\n"
    assert is_contract(_doc(f"{misread}{CONTRACT_TITLE}\n{SIGNS}"))


def test_title_below_line_fifteen_is_found() -> None:
    letterhead = "CÔNG TY TNHH SAO MAI\nĐịa chỉ: Đường Ví Dụ 1\n" + "-----------\n" * 14
    assert is_contract(_doc(f"{letterhead}{CONTRACT_TITLE}\n{SIGNS}"))


def test_short_mixed_case_line_above_an_appendix_title_is_not_the_head() -> None:
    appendix = (
        "Bản sao\nPHỤ LỤC SỐ 01\n"
        "Phụ lục này là một phần không tách rời của hợp đồng số 12/2026/HĐ-VD.\n"
    )
    assert is_contract(_doc(appendix))


def test_ordinary_mixed_case_line_above_the_title_does_not_stop_the_search() -> None:
    text = "Các bên cùng có mặt tại văn phòng công ty\n"
    assert is_contract(_doc(f"{text}{CONTRACT_TITLE}\n{SIGNS}"))


def test_contract_sentence_in_the_body_is_not_a_title() -> None:
    body = "Hợp đồng này có hiệu lực kể từ ngày ký kết.\n"
    assert not is_contract(_doc(f"{body}{SIGNS}"))


def test_unknown_all_capital_line_above_the_contract_word_is_not_a_contract() -> None:
    assert not is_contract(_doc(f"BẢNG KÊ CHI TIẾT\n{CONTRACT_TITLE}\n{SIGNS}"))


def test_other_kind_first_and_contract_word_later_is_not_a_contract() -> None:
    assert not is_contract(_doc(f"ĐỀ NGHỊ THANH TOÁN\n{CONTRACT_TITLE}\n{SIGNS}"))


@pytest.mark.parametrize(
    "title",
    [
        "BIÊN BẢN NGHIỆM THU / CONTRACT MINUTES",  # Vietnamese part first
        "CONTRACT MINUTES / BIÊN BẢN NGHIỆM THU",  # English part first
    ],
)
def test_bilingual_title_with_another_kind_is_not_a_contract(title: str) -> None:
    assert not is_contract(_doc(f"{title}\n{SIGNS}"))


def test_bilingual_title_split_by_a_slash_is_a_contract() -> None:
    assert is_contract(_doc(f"HỢP ĐỒNG / CONTRACT\n{SIGNS}"))


def test_appendix_reference_survives_ocr_errors() -> None:
    appendix = (
        "PHỤ LỤC SỐ 01\nPhụ lục này là một phần không tách rời của h0p dong s0 12/2026/HĐ-VD.\n"
    )
    assert is_contract(_doc(appendix))


def test_contract_title_with_a_date_on_the_same_line_is_found() -> None:
    assert is_contract(_doc(f"{CONTRACT_TITLE} NGÀY 05/03/2026\n{SIGNS}"))


@pytest.mark.parametrize("later", ["HỢP ĐỒNG SỐ 12", "HỢP ĐỒNG MUA BÁN"])
def test_another_kind_with_a_date_on_the_same_line_still_comes_first(later: str) -> None:
    assert not is_contract(_doc(f"BIÊN BẢN NGHIỆM THU NGÀY 05/03/2026\n{later}\n{SIGNS}"))
