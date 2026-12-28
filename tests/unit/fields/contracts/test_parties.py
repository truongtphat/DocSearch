"""Party fields of the contract reader (M15-T08): role, name and tax code of each party."""

from __future__ import annotations

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.domain.document_lists import PARTY_NAME, PARTY_ROLE, PARTY_TAX_CODE
from docsearch.fields.contracts.scan_repair import OCR_LETTER
from docsearch.fields.finders.base import ROLE_JOINED
from tests.unit.fields.contracts.support import (
    SALE_HEADER,
    TAX_BUYER,
    TAX_SELLER,
    by_name,
    party_names,
    party_roles,
    party_tax_codes,
    read_fields,
    sale_text,
)

NO_TAX_PARTY = "Tài khoản: 0123 456 789 tại ngân hàng demo."


def test_each_party_has_its_role_name_and_tax_code_in_page_order() -> None:
    fields = read_fields(sale_text())
    assert party_roles(fields) == {0: "BÊN BÁN", 1: "BÊN MUA"}
    assert party_names(fields) == {
        0: "Công ty TNHH Demo An Bình",
        1: "Công ty Cổ phần Demo Sao Mai",
    }
    assert party_tax_codes(fields) == {0: TAX_SELLER, 1: TAX_BUYER}


def test_a_role_letter_is_not_part_of_the_role() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "Bên cung cấp dịch vụ (Bên A): Công ty Demo Mây Xanh, mã số thuế 3456789012.",
            "Địa chỉ: Số 3 Đường Demo",
        ]
    )
    assert party_roles(read_fields(text)) == {0: "Bên cung cấp dịch vụ"}


def test_tax_code_with_no_party_is_dropped() -> None:
    text = "\n".join([*SALE_HEADER, "Mã số thuế: 5555555555", "BÊN A:", "Công ty Demo Hồng"])
    fields = read_fields(text)
    assert party_names(fields) == {0: "Công ty Demo Hồng"}
    assert party_tax_codes(fields) == {}


def test_tax_code_belongs_to_the_party_whose_block_holds_it() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "BÊN A:",
            "Công ty Demo Hồng",
            "Địa chỉ: Số 4 Đường Demo",
            "BÊN B:",
            "Công ty Demo Lam",
            f"Mã số thuế: {TAX_BUYER}",
        ]
    )
    assert party_tax_codes(read_fields(text)) == {1: TAX_BUYER}


def test_tax_code_more_than_fifteen_lines_below_a_party_is_not_its_own() -> None:
    filler = [f"Dòng nội dung số {n}." for n in range(16)]
    text = "\n".join(
        [*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", *filler, f"Mã số thuế: {TAX_SELLER}"]
    )
    assert party_tax_codes(read_fields(text)) == {}


def test_check_digit_failure_gives_check_with_reasons() -> None:
    tax = by_name(read_fields(sale_text()), "party_tax_code", 0)
    assert tax is not None
    assert tax.level is FieldLevel.CHECK
    assert "check_digit_failed" in tax.reasons


def test_two_tax_codes_in_one_block_give_check_with_competing_values() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "BÊN A:",
            "Công ty Demo Hồng",
            "Mã số thuế: 3456789012",
            "Mã số thuế: 4567890123",
        ]
    )
    tax = by_name(read_fields(text), "party_tax_code", 0)
    assert tax is not None
    assert tax.level is FieldLevel.CHECK
    assert "competing_values" in tax.reasons


def test_more_than_six_parties_keep_the_first_two_with_a_doubt() -> None:
    blocks: list[str] = []
    for n in range(7):
        blocks += [f"BÊN {n}:", f"Công ty Demo Số {n}"]
    fields = read_fields("\n".join([*SALE_HEADER, *blocks]))
    assert sorted(party_names(fields)) == [0, 1]
    for item in (by_name(fields, PARTY_NAME, 0), by_name(fields, PARTY_NAME, 1)):
        assert item is not None
        assert item.level is FieldLevel.CHECK
        assert "many_parties" in item.reasons


def test_name_without_a_role_heading_stays_check() -> None:
    text = "\n".join([*SALE_HEADER, "CÔNG TY Q", "Địa chỉ: 1 Phố Demo", "Đại diện: Ông X"])
    name = by_name(read_fields(text), PARTY_NAME, 0)
    assert name is not None
    assert name.level is FieldLevel.CHECK
    assert "no_role" in name.reasons


def test_blank_form_gives_no_party() -> None:
    text = "\n".join(
        [*SALE_HEADER, "Bên A: ........................", "Bên B: ........................"]
    )
    fields = read_fields(text)
    assert party_names(fields) == {}
    assert party_roles(fields) == {}


def test_party_with_no_tax_code_gives_no_tax_field() -> None:
    text = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", NO_TAX_PARTY])
    fields = read_fields(text)
    assert party_names(fields) == {0: "Công ty Demo Hồng"}
    assert party_tax_codes(fields) == {}


def test_a_party_named_again_under_another_role_is_listed_once() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "BÊN CHO THUÊ:",
            "Công ty Demo Hoa Đăng",
            "BÊN CUNG CẤP:",
            "Công ty Demo Hoa Đăng",
        ]
    )
    fields = read_fields(text)
    assert party_roles(fields) == {0: "BÊN CHO THUÊ"}
    assert party_names(fields) == {0: "Công ty Demo Hoa Đăng"}


def test_the_signature_block_and_the_articles_add_no_party() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", "BÊN B:", "Công ty Demo Lam"])
    second = "Điều 1. Nội dung\nBÊN C:\nCông ty Demo Khác\nBÊN A:\nCông ty Demo Hồng"
    assert party_roles(read_fields(first, second)) == {0: "BÊN A", 1: "BÊN B"}


def test_party_index_follows_page_order_across_pages() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng"])
    second = "BÊN B:\nCông ty Demo Lam"
    fields = read_fields(first, second)
    assert party_roles(fields) == {0: "BÊN A", 1: "BÊN B"}
    name = by_name(fields, PARTY_NAME, 1)
    assert name is not None
    assert name.page == 2


@pytest.mark.parametrize("index", [0, 1])
def test_party_fields_carry_page_and_span_of_the_name(index: int) -> None:
    text = sale_text()
    name = by_name(read_fields(text), PARTY_NAME, index)
    assert name is not None
    assert name.span is not None
    assert text[name.span.start : name.span.end] == name.raw


SHOWCASE_LEASE = (
    "Bên A (bên cho thuê): Công ty TNHH Trúc Xanh Mẫu, do bà Trần Ngọc Mai, Giám đốc, đại diện."
)


def test_representative_after_the_name_is_not_part_of_the_name() -> None:
    fields = read_fields("\n".join([*SALE_HEADER, SHOWCASE_LEASE]))
    name = by_name(fields, PARTY_NAME, 0)
    assert name is not None
    assert (name.value, name.level, name.reasons) == (
        "Công ty TNHH Trúc Xanh Mẫu",
        FieldLevel.SURE,
        ("labelled",),
    )


def test_comma_in_the_name_lowers_the_name_only() -> None:
    plain = "\n".join([*SALE_HEADER, "Bên A: Công ty Demo Mây Xanh", "Mã số thuế: 3456789012"])
    comma = "\n".join(
        [*SALE_HEADER, "Bên A: Công ty Sản xuất, Thương mại Demo", "Mã số thuế: 3456789012"]
    )
    name = by_name(read_fields(comma), PARTY_NAME, 0)
    assert name is not None
    assert (name.value, name.level) == ("Công ty Sản xuất, Thương mại Demo", FieldLevel.CHECK)
    assert "name_cut" in name.reasons
    fields_comma, fields_plain = read_fields(comma), read_fields(plain)
    role = by_name(fields_comma, PARTY_ROLE, 0)
    assert role is not None
    assert (role.value, role.level) == ("Bên A", FieldLevel.SURE)
    tax_comma = by_name(fields_comma, PARTY_TAX_CODE, 0)
    tax_plain = by_name(fields_plain, PARTY_TAX_CODE, 0)
    assert tax_comma is not None
    assert tax_plain is not None
    assert (tax_comma.value, tax_comma.level, tax_comma.reasons) == (
        tax_plain.value,
        tax_plain.level,
        tax_plain.reasons,
    )


def test_two_headings_with_wrapped_address_and_bank_line_keep_their_tax_codes() -> None:
    # M15-T39: each address and bank line wraps; each tax code belongs to its own party.
    text = "\n".join(
        [
            "Chủ đầu tư (Bên A): BỆNH VIỆN DEMO",
            "Địa chỉ: 12 Phố Ví Dụ, Thành phố Hồ Chí",
            "Minh, Việt Nam.",
            "Tài khoản: 000111 Tại Ngân hàng Demo \u2013",
            "chi nhánh Cà Mau.",
            "Điện thoại: 000 000 0000",
            f"Mã số thuế: {TAX_SELLER}",
            "Nhà thầu (Bên bán): CÔNG TY DEMO MỘT",
            "Địa chỉ: 34 Phố Ví Dụ, Quận Demo, Thành phố Hồ Chí",
            "Minh, Việt Nam.",
            "Tài khoản: 000222 Tại Ngân hàng Demo \u2013",
            "chi nhánh Cà Mau.",
            "Điện thoại: 000 000 1111",
            f"Mã số thuế: {TAX_BUYER}",
        ]
    )
    fields = read_fields(text)
    assert party_names(fields) == {0: "BỆNH VIỆN DEMO", 1: "CÔNG TY DEMO MỘT"}
    assert party_tax_codes(fields) == {0: TAX_SELLER, 1: TAX_BUYER}


# M15-T40 step 4: a scanned party name gets the accents of its fixed phrases; text does not.
@pytest.mark.parametrize(
    ("written", "value"),
    [
        ("CÔNG TY CO PHAN DƯỢC PHAM MẪU", "CÔNG TY CỔ PHẦN DƯỢC PHẨM MẪU"),
        ("CÔNG TY CỎ PHÀN DƯỢC PHẢM MẪU", "CÔNG TY CỔ PHẦN DƯỢC PHẨM MẪU"),
        ("BỆNH VIEN DA KHOA VI DU", "BỆNH VIỆN ĐA KHOA VI DU"),
    ],
)
def test_scanned_party_name_gets_the_accents_and_stays_check(written: str, value: str) -> None:
    text = "\n".join([*SALE_HEADER, f"BÊN A: {written}", f"Mã số thuế: {TAX_SELLER}"])
    name = by_name(read_fields(text, source=RecordSource.SCAN), PARTY_NAME, 0)
    assert name is not None
    assert (name.value, name.level) == (value, FieldLevel.CHECK)
    assert OCR_LETTER in name.reasons
    assert name.raw == written
    assert text[name.span.start : name.span.end] == written


@pytest.mark.parametrize("source", [RecordSource.TEXT, RecordSource.WORD])
def test_text_and_word_party_name_keep_the_words_as_written(source: RecordSource) -> None:
    text = "\n".join([*SALE_HEADER, "BÊN A: CÔNG TY CO PHAN DƯỢC PHAM MẪU"])
    name = by_name(read_fields(text, source=source), PARTY_NAME, 0)
    assert name is not None
    assert name.value == "CÔNG TY CO PHAN DƯỢC PHAM MẪU"
    assert OCR_LETTER not in name.reasons


# M15-T40 step 5: "Bênbán  : CÔNG TY DEMO MỘT" is the role "Bên bán"; the party stays check.
def test_role_written_as_one_word_gives_the_role_and_a_check() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "Bênbán  : CÔNG TY DEMO MỘT",
            f"Mã số thuế: {TAX_SELLER}",
            "Bênmua: CÔNG TY DEMO HAI",
            f"Mã số thuế: {TAX_BUYER}",
        ]
    )
    fields = read_fields(text)
    assert party_roles(fields) == {0: "Bên bán", 1: "Bên mua"}
    assert party_names(fields) == {0: "CÔNG TY DEMO MỘT", 1: "CÔNG TY DEMO HAI"}
    role = by_name(fields, PARTY_ROLE, 0)
    assert role is not None
    assert (role.raw, role.level) == ("Bênbán", FieldLevel.CHECK)
    assert ROLE_JOINED in role.reasons
    assert text[role.span.start : role.span.end] == role.raw


def test_a_word_that_starts_like_a_role_is_no_heading() -> None:
    text = "\n".join([*SALE_HEADER, "Bênh vực: CÔNG TY DEMO BỐN", f"Mã số thuế: {TAX_SELLER}"])
    assert party_roles(read_fields(text)) == {}


# M15-T40 step 8: a tax code at the top of the next page belongs to the last party of the page
# before, when that party has none; the doubt "next_page" keeps it check.
NEXT_PAGE = "next_page"


def test_tax_code_at_the_top_of_the_next_page_belongs_to_the_last_party() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", "Địa chỉ: Số 4 Đường Demo"])
    second = f"Mã số thuế: {TAX_SELLER}\nĐiều 1. Nội dung"
    tax = by_name(read_fields(first, second, source=RecordSource.SCAN), PARTY_TAX_CODE, 0)
    assert tax is not None
    assert (tax.value, tax.page, tax.level) == (TAX_SELLER, 2, FieldLevel.CHECK)
    assert NEXT_PAGE in tax.reasons


def test_tax_code_after_an_article_on_the_next_page_is_no_party_tax() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng"])
    second = f"Điều 1. Nội dung\nMã số thuế: {TAX_SELLER}"
    assert party_tax_codes(read_fields(first, second, source=RecordSource.SCAN)) == {}


def test_party_with_its_own_tax_code_keeps_it_and_the_next_page_gives_none() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", f"Mã số thuế: {TAX_BUYER}"])
    second = f"Mã số thuế: {TAX_SELLER}"
    fields = read_fields(first, second, source=RecordSource.SCAN)
    assert party_tax_codes(fields) == {0: TAX_BUYER}
    tax = by_name(fields, PARTY_TAX_CODE, 0)
    assert tax is not None
    assert NEXT_PAGE not in tax.reasons


@pytest.mark.parametrize(("above", "expected"), [(14, {0: TAX_SELLER}), (15, {})])
def test_next_page_tax_code_stands_within_the_first_fifteen_lines(
    above: int, expected: dict[int, str]
) -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng"])
    filler = [f"Dòng nội dung số {n}." for n in range(above)]
    second = "\n".join([*filler, f"Mã số thuế: {TAX_SELLER}"])
    assert party_tax_codes(read_fields(first, second, source=RecordSource.SCAN)) == expected


def test_next_page_tax_code_of_a_party_left_out_goes_to_no_other_party() -> None:
    lines = [f"BÊN {letter}: Công ty Demo {letter}{letter}" for letter in "ABCDEFG"]
    first = "\n".join([*SALE_HEADER, *lines])
    fields = read_fields(first, f"Mã số thuế: {TAX_SELLER}", source=RecordSource.SCAN)
    assert len(party_names(fields)) == 2
    assert party_tax_codes(fields) == {}


def test_tax_code_more_than_fifteen_lines_down_the_next_page_is_no_party_tax() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng"])
    filler = [f"Dòng nội dung số {n}." for n in range(16)]
    second = "\n".join([*filler, f"Mã số thuế: {TAX_SELLER}"])
    assert party_tax_codes(read_fields(first, second, source=RecordSource.SCAN)) == {}


def test_text_next_page_tax_code_is_no_party_tax() -> None:
    first = "\n".join([*SALE_HEADER, "BÊN A:", "Công ty Demo Hồng", "Địa chỉ: Số 4 Đường Demo"])
    second = f"Mã số thuế: {TAX_SELLER}\nĐiều 1. Nội dung"
    assert party_tax_codes(read_fields(first, second)) == {}


# M15-T41: the second party's representative bracket wraps onto the next line.
def test_wrapped_second_party_keeps_its_name_role_and_tax_code() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "BÊN A:",
            "Công ty TNHH Demo An Bình",
            f"Mã số thuế: {TAX_SELLER}",
            "Công ty Demo Hai, do ông Nguyễn Văn Mẫu, Giám đốc, đại",
            'diện (sau đây gọi là "Bên B")',
            f"Mã số thuế: {TAX_BUYER}",
        ]
    )
    fields = read_fields(text)
    assert party_roles(fields) == {0: "BÊN A", 1: "Bên B"}
    assert party_names(fields) == {0: "Công ty TNHH Demo An Bình", 1: "Công ty Demo Hai"}
    assert party_tax_codes(fields) == {0: TAX_SELLER, 1: TAX_BUYER}
