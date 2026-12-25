"""Cause H of M15-T30: the buyer block after an unlabelled letterhead.

"Người mua hàng" beside its name is a heading; "Họ tên người mua hàng" with nothing beside it
owns the "Tên đơn vị" name below it. The signature block at the foot repeats "Người mua hàng" and
"Người bán hàng" with "(Ký, ghi rõ họ tên)" and "Ký bởi:" lines: they never give a name.
"""

from __future__ import annotations

from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
SELLER: list[Row] = [
    [("Công ty TNHH Vận tải Đồi Thông Thử Nghiệm", 56)],
    [("Mã số thuế: 6699029979", 56)],
]
ITEMS: list[Row] = [
    [("STT Tên hàng hóa, dịch vụ", 56), ("Thành tiền", 484)],
    [("1 Hàng hóa mẫu", 56), ("100 000", 484)],
]
TOTAL: list[Row] = [[("Tổng cộng tiền thanh toán", 300), ("100 000", 484)]]
SIGNATURE: list[Row] = [
    [("Người mua hàng", 56), ("Người bán hàng", 300)],
    [("(Ký, ghi rõ họ tên)", 56), ("(Ký, ghi rõ họ tên)", 300)],
    [("Ký bởi: Công ty TNHH Vận tải Đồi Thông Thử Nghiệm", 300)],
]
BUYER = "Công ty TNHH Sản xuất Gió Biếc Hư Cấu"


def _fields(*head: Row) -> dict[str, object]:
    rows: list[Row] = [TITLE, *SELLER, *head, *ITEMS, *TOTAL, *SIGNATURE]
    return {name: item for name, item in fields_of(document_of(rows)).items()}


def test_buyer_heading_beside_its_name_gives_the_name_and_the_code() -> None:
    fields = _fields(
        [("Người mua hàng", 56), (BUYER, 200)],
        [("Mã số thuế: 5612620970", 56)],
    )
    assert fields["buyer_name"].value == BUYER
    assert fields["buyer_tax_code"].value == "5612620970"


def test_empty_person_heading_is_the_anchor_of_the_name_below_it() -> None:
    fields = _fields(
        [("Họ tên người mua hàng", 56)],
        [("Tên đơn vị", 56), (BUYER, 200)],
        [("Mã số thuế", 56), ("5612620970", 200)],
    )
    assert fields["buyer_name"].value == BUYER
    assert fields["buyer_tax_code"].value == "5612620970"


def test_signature_block_alone_gives_no_buyer_name() -> None:
    fields = _fields()
    assert "buyer_name" not in fields
    assert "buyer_tax_code" not in fields


def test_signature_block_never_gives_a_name_next_to_the_real_buyer() -> None:
    fields = _fields(
        [("Người mua hàng", 56), (BUYER, 200)],
        [("Mã số thuế: 5612620970", 56)],
    )
    assert fields["buyer_name"].value == BUYER
    assert fields["buyer_name"].value != "Ký bởi: Công ty TNHH Vận tải Đồi Thông Thử Nghiệm"
