"""The seller and the buyer: names and tax codes from their blocks (M15-T13, step 3-4)."""

from __future__ import annotations

import pytest

from tests.unit.fields.invoices.page_builder import SAMPLE_INVOICE, document_of, fields_of

SELLER = "Công ty TNHH Tư vấn Hạt Giống Mẫu"
BUYER = "Công ty TNHH Dịch vụ Suối Bạc Mẫu"


def _sample_rows() -> list[list[tuple[str, float]]]:
    return [list(row) for row in SAMPLE_INVOICE[0]]


def test_seller_and_buyer_names_are_read_from_their_blocks() -> None:
    fields = fields_of(document_of(SAMPLE_INVOICE[0]))
    assert fields["seller_name"].value == SELLER
    assert fields["buyer_name"].value == BUYER


def test_tax_code_of_the_seller_is_read_and_checked() -> None:
    field = fields_of(document_of(SAMPLE_INVOICE[0]))["seller_tax_code"]
    assert field.value == "0101234567"
    assert field.level.value == "check"
    assert "check_failed" in field.reasons


def test_name_after_the_person_label_is_the_buyer_when_no_organisation() -> None:
    rows = [
        [("Bên mua hàng:", 300)],
        [("Họ tên người mua hàng: Trần Thị Mẫu", 300)],
    ]
    assert fields_of(document_of(rows))["buyer_name"].value == "Trần Thị Mẫu"


def test_organisation_name_wins_over_the_person_name() -> None:
    rows = [
        [("Bên mua hàng:", 300)],
        [("Họ tên người mua hàng: Trần Thị Mẫu", 300)],
        [("Tên đơn vị: Công ty TNHH Dịch vụ Suối Bạc Mẫu", 300)],
    ]
    assert fields_of(document_of(rows))["buyer_name"].value == BUYER


def test_signature_block_is_no_party() -> None:
    rows = [*_sample_rows(), [("Được ký bởi: Công ty TNHH Ký Mẫu", 50)]]
    assert fields_of(document_of(rows))["seller_name"].value == SELLER


def test_provider_line_at_the_foot_is_no_party() -> None:
    rows = [*_sample_rows(), [("Đơn vị cung cấp hóa đơn: Công ty Cung Cấp Mẫu", 50)]]
    assert fields_of(document_of(rows))["seller_name"].value == SELLER


def test_letterhead_name_above_the_tax_code_is_check_not_sure() -> None:
    rows = [
        [("CÔNG TY TNHH MẪU HƯ CẤU", 50)],
        [("Mã số thuế: 0101234567", 50)],
        [("Người mua", 300)],
        [("Mã số thuế: không có", 300)],
    ]
    field = fields_of(document_of(rows))["seller_name"]
    assert field.value == "CÔNG TY TNHH MẪU HƯ CẤU"
    assert field.level.value == "check"


def test_blank_tax_code_gives_no_value() -> None:
    rows = [[("Bên bán hàng:", 50)], [("Mã số thuế:", 50)]]
    assert "seller_tax_code" not in fields_of(document_of(rows))


def test_not_applicable_tax_code_gives_no_value() -> None:
    rows = [[("Bên mua hàng:", 300)], [("Mã số thuế: không có", 300)]]
    assert "buyer_tax_code" not in fields_of(document_of(rows))


def test_english_party_headings_read_their_names() -> None:
    rows = [
        [("Seller: Mau Mot Co., Ltd", 50)],
        [("Tax code: 0101234567", 50)],
        [("Buyer: Mau Hai Co., Ltd", 300)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["seller_name"].value == "Mau Mot Co., Ltd"
    assert fields["buyer_name"].value == "Mau Hai Co., Ltd"
    assert fields["seller_tax_code"].value == "0101234567"


def test_bare_party_heading_takes_the_company_line_below() -> None:
    rows = [[("NGƯỜI BÁN", 50)], [("Công ty TNHH Mẫu Một", 50)]]
    assert fields_of(document_of(rows))["seller_name"].value == "Công ty TNHH Mẫu Một"


def test_bare_party_heading_with_a_person_below_gives_no_name() -> None:
    rows = [[("NGƯỜI BÁN", 50)], [("Nguyễn Văn Mẫu", 50)]]
    assert "seller_name" not in fields_of(document_of(rows))


def test_numbered_party_label_is_read() -> None:
    rows = [[("1. Đơn vị bán hàng: Công ty TNHH Mẫu Một", 50)], [("Mã số thuế: 0101234567", 50)]]
    assert fields_of(document_of(rows))["seller_name"].value == "Công ty TNHH Mẫu Một"


def test_customer_and_company_name_labels_are_read() -> None:
    rows = [
        [("Khách hàng: Công ty TNHH Mẫu Hai", 300)],
        [("Company name: Mau Hai Co., Ltd", 50)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["buyer_name"].value == "Công ty TNHH Mẫu Hai"


def test_name_label_naming_the_buyer_below_a_seller_heading_is_the_buyer() -> None:
    rows = [
        [("Đơn vị bán hàng:", 50)],
        [("Tên đơn vị mua hàng: Công ty TNHH Mẫu Hai", 50)],
        [("Mã số thuế: 0109876543", 50)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["buyer_name"].value == "Công ty TNHH Mẫu Hai"
    assert fields["buyer_tax_code"].value == "0109876543"
    assert "seller_name" not in fields


def test_letterhead_company_is_read_past_an_address_line() -> None:
    rows = [
        [("CÔNG TY TNHH MẪU MỘT", 50)],
        [("Địa chỉ: Số 88 đường Mẫu, Hà Nội", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["seller_name"].value == "CÔNG TY TNHH MẪU MỘT"
    assert fields["seller_name"].level.value == "check"


def test_letterhead_with_no_company_line_gives_no_name() -> None:
    rows = [
        [("Nguyễn Văn Mẫu", 50)],
        [("Địa chỉ: Số 88 đường Mẫu, Hà Nội", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    fields = fields_of(document_of(rows))
    assert "seller_name" not in fields
    assert fields["seller_tax_code"].value == "0101234567"


def test_wrapped_name_with_a_capital_below_is_check_with_a_doubt() -> None:
    rows = [
        [("Đơn vị bán hàng: Công ty TNHH Thương mại và Dịch vụ", 50)],
        [("Kỹ thuật Mẫu Một", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    field = fields_of(document_of(rows))["seller_name"]
    assert field.value.endswith("Kỹ thuật Mẫu Một")
    assert field.level.value == "check"
    assert "name_wrapped" in field.reasons


def test_wrapped_name_continued_in_lower_case_is_joined_and_sure() -> None:
    rows = [
        [("Đơn vị bán hàng: Công ty TNHH Mẫu", 50)],
        [("và Dịch vụ Mẫu", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    field = fields_of(document_of(rows))["seller_name"]
    assert field.value == "Công ty TNHH Mẫu và Dịch vụ Mẫu"
    assert field.level.value == "sure"


@pytest.mark.parametrize("ordinal", ["I. ", "(1) ", "2) "])
def test_other_ordinals_before_a_party_label_are_read(ordinal: str) -> None:
    rows = [
        [(f"{ordinal}Đơn vị bán hàng: Công ty TNHH Mẫu Một", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    assert fields_of(document_of(rows))["seller_name"].value == "Công ty TNHH Mẫu Một"
