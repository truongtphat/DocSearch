"""What a wrapped name may take in, and what it never takes in (M15-T13, fix round 3, item 3).

An address, a contact or web line, a second company name, a bracketed note or a line with a field
never continues a name; a name that keeps the rest of its label or a field on its line gives no
name at all.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_fields import FieldLevel
from docsearch.fields.invoices.lines import is_name_break
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
TAX: Row = [("Mã số thuế: 0101234567", 50)]
NAME = "Công ty TNHH Mẫu Một"


def _seller_rows(*lines: str) -> list[Row]:
    return [TITLE, [(lines[0], 50)], *[[(text, 50)] for text in lines[1:]], TAX]


@pytest.mark.parametrize(
    "follower",
    [
        "Số 5 Phố Giả Định, Hà Nội",
        "Lô 3 Khu công nghiệp Mẫu",
        "Tầng 2 Tòa nhà Thử Nghiệm",
        "Đường Hư Cấu, Phường Mẫu",
        "www.mau-mot.example.vn",
        "Email: lien-he-mot.example",
        "CÔNG TY CỔ PHẦN BAO THỬ",
        "(Đơn vị đã được ủy quyền)",
        "Điện thoại: 0912 345 678",
        "Số tài khoản 000123456789",
    ],
)
def test_a_line_that_is_no_name_part_is_not_joined(follower: str) -> None:
    fields = fields_of(document_of(_seller_rows(f"Đơn vị bán hàng: {NAME}", follower)))
    assert fields["seller_name"].value == NAME


@pytest.mark.parametrize(
    "line",
    ["Số 5 Phố Giả Định", "Tòa nhà Thử Nghiệm", "Công ty CP Bao Thử", "Hà Nội", "www.a.vn"],
)
def test_such_a_line_is_a_name_break(line: str) -> None:
    assert is_name_break(line) is True


def test_a_plain_name_line_is_no_break() -> None:
    assert is_name_break("Thông Thử Nghiệm") is False


def test_a_name_is_cut_before_a_following_field_on_its_line() -> None:
    rows = [TITLE, [(f"Đơn vị bán hàng: {NAME} Mã số thuế: 0101234567", 50)], TAX]
    value = fields_of(document_of(rows))["seller_name"].value
    assert value == NAME


def test_the_english_part_of_a_label_is_not_in_the_name() -> None:
    rows = [TITLE, [(f"Đơn vị bán hàng / Seller: {NAME}", 50)], TAX]
    assert fields_of(document_of(rows))["seller_name"].value == NAME


def test_a_name_wrapped_onto_a_continuing_line_is_joined() -> None:
    fields = fields_of(
        document_of(
            _seller_rows("Đơn vị bán hàng: Công ty TNHH Thương mại và Dịch vụ", "Kỹ thuật Mẫu Một")
        )
    )
    assert fields["seller_name"].value == "Công ty TNHH Thương mại và Dịch vụ Kỹ thuật Mẫu Một"


@pytest.mark.parametrize(
    "tail",
    [
        " MST 0101234567",
        " - MST 0101234567",
        ", MST: 0101234567",
        " (MST 0101234567)",
        " Tax ID 0101234567",
        " 0101234567",
        " / 0101234567",
        " ĐT 0000 000",
        " Địa chỉ Phố Giả Định",
    ],
)
def test_a_name_ends_before_a_field_without_a_colon_and_is_not_sure(tail: str) -> None:
    rows = [TITLE, [(f"Đơn vị bán hàng: {NAME}{tail}", 50)], TAX]
    field = fields_of(document_of(rows))["seller_name"]
    assert (field.value, field.level) == (NAME, FieldLevel.CHECK)


@pytest.mark.parametrize("name", [f"{NAME}, Hà Nội", f"{NAME} - Hà Nội"])
def test_a_name_with_a_comma_or_a_dash_stays_whole_and_is_not_sure(name: str) -> None:
    field = fields_of(document_of([TITLE, [(f"Đơn vị bán hàng: {name}", 50)], TAX]))["seller_name"]
    assert (field.value, field.level) == (name, FieldLevel.CHECK)


@pytest.mark.parametrize(
    "name", [NAME, "Mau Mot Co., Ltd", "Công ty CP ĐT XD Mẫu Một", "Công ty Xây dựng Mẫu 123"]
)
def test_a_plain_name_stays_whole_and_sure(name: str) -> None:
    field = fields_of(document_of([TITLE, [(f"Đơn vị bán hàng: {name}", 50)], TAX]))["seller_name"]
    assert (field.value, field.level) == (name, FieldLevel.SURE)


def test_a_dash_between_the_label_and_the_name_is_not_in_the_name() -> None:
    rows = [TITLE, [(f"Bên bán - {NAME}", 50)], TAX]
    assert fields_of(document_of(rows))["seller_name"].value == NAME


@pytest.mark.parametrize("label", ["Ký hiệu (Serial No.)", "Ký hiệu (Serial No)"])
def test_a_stop_inside_the_bracket_of_a_label_does_not_hide_the_value(label: str) -> None:
    fields = fields_of(document_of([TITLE, [(f"{label}: 1C26TAA", 50)], TAX]))
    assert (fields["invoice_form"].value, fields["invoice_serial"].value) == ("1", "C26TAA")
