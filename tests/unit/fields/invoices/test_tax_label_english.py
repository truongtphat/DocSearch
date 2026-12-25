"""Causes I and J of M15-T30: a label with its English form on the next line, and a letterhead.

"Mã số thuế" with "(Tax code)" on the line below takes the value beside that English line. The
tax code of a letterhead (a company name above the title, the code under it) gives the seller
name too, as check (the position alone is no sure name). A tax authority code ("Mã của cơ quan
thuế") and a lookup code are never a tax code.
"""

from __future__ import annotations

from docsearch.domain.document_fields import FieldLevel
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 269)]
SELLER_NAME = "Công ty TNHH Sao Mai Hư Cấu"
SELLER_CODE = "3023788577"
ITEMS: list[Row] = [
    [("STT Tên hàng hóa, dịch vụ", 56), ("Thành tiền", 484)],
    [("1 Hàng hóa mẫu", 56), ("100 000", 484)],
]


def _fields(*rows: Row) -> dict[str, object]:
    return {name: item for name, item in fields_of(document_of([*rows, *ITEMS])).items()}


def test_code_beside_the_english_line_below_the_label_is_the_seller_code() -> None:
    fields = _fields(
        [("Đơn vị bán hàng", 56)],
        [(SELLER_NAME, 56)],
        [("Mã số thuế", 56)],
        [("(Tax code)", 56), (SELLER_CODE, 166)],
    )
    assert fields["seller_tax_code"].value == SELLER_CODE


def test_english_line_below_the_label_with_the_code_beside_a_buyer_block() -> None:
    fields = _fields(
        [("Đơn vị bán hàng", 56)],
        [(SELLER_NAME, 56)],
        [("Mã số thuế: 1234567891", 56)],
        [("Người mua hàng", 300)],
        [("Mã số thuế", 300)],
        [("(Tax code)", 300), ("5612620970", 420)],
    )
    assert fields["buyer_tax_code"].value == "5612620970"


def test_english_line_with_no_code_beside_it_gives_no_code() -> None:
    fields = _fields(
        [("Đơn vị bán hàng", 56)],
        [(SELLER_NAME, 56)],
        [("Mã số thuế", 56)],
        [("(Tax code)", 56)],
    )
    assert "seller_tax_code" not in fields


def test_tax_authority_code_is_never_the_seller_code() -> None:
    fields = _fields(
        [("Đơn vị bán hàng", 56)],
        [(SELLER_NAME, 56)],
        [("Mã của cơ quan thuế: 005E75BE24408CE150C22867E4A7A64EF8", 56)],
        [("Mã số thuế: " + SELLER_CODE, 56)],
    )
    assert fields["seller_tax_code"].value == SELLER_CODE


def test_letterhead_name_above_the_title_and_code_under_it() -> None:
    fields = _fields(
        [(SELLER_NAME, 56)],
        [("Địa chỉ", 56), ("Số 88 Đường Demo, Phường Giả Lập, TP Ví Dụ", 166)],
        [("Mã số thuế", 56)],
        [("(Tax code)", 56), (SELLER_CODE, 166)],
        TITLE,
        [("Người mua hàng", 56)],
        [("Công ty TNHH Dịch vụ Suối Bạc Mẫu", 200)],
        [("Mã số thuế", 56), ("1090053550", 200)],
    )
    assert fields["seller_tax_code"].value == SELLER_CODE
    assert fields["seller_name"].value == SELLER_NAME
    assert fields["seller_name"].level is FieldLevel.CHECK
