"""Wording classes of the contract reader (M15-T20): one hand-made paper per class, not a family.

Each test writes one short paper in one wording (English titles, bilingual numbers, a role with a
description, a VAT remark, a list of totals, a term with a sentence after it, and so on) and checks
the one field the class is about. Names, addresses and tax codes are fictional; tax codes fail the
check digit on purpose.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.document_lists import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    DURATION,
    END_DATE,
    PARTY_ROLE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
)
from docsearch.fields.contracts import ContractReader
from tests.unit.fields.contracts.support import by_name, doc, party_names, read_fields

TAX_BUYER: str = "2345678901"  # fails the check digit on purpose
TAX_SELLER: str = "1234567890"  # fails the check digit on purpose


def test_english_title_ending_in_contract_is_a_contract() -> None:
    paper = "\n".join(
        [
            "PURCHASE CONTRACT",
            "Contract No.: PC-26-0031",
            "This contract is made on 5 March 2026 between the parties below.",
            "The Buyer:",
            "Name: Demo Trading Company Limited",
            f"Tax code: {TAX_BUYER}",
            "The Seller:",
            "Name: Demo Supply Company Limited",
            f"Tax code: {TAX_SELLER}",
            "Article 1. Goods",
            "Total contract value: USD 3,000.00.",
        ]
    )
    assert ContractReader().recognise(doc(paper)) is True
    value = by_name(read_fields(paper), CONTRACT_VALUE)
    assert value is not None and value.value == Decimal("3000.00")
    assert value.level is FieldLevel.SURE


def test_english_title_of_another_kind_is_refused() -> None:
    paper = "\n".join(
        [
            "REQUEST FOR CONTRACT EXTENSION",
            "The Seller:",
            "Name: Demo Supply Company Limited",
            "Article 1. Extension",
        ]
    )
    assert ContractReader().recognise(doc(paper)) is False


def test_thoa_thuan_needs_two_parties_and_one_more_sign() -> None:
    without_parties = "\n".join(
        [
            "THỎA THUẬN HỢP TÁC NGHIÊN CỨU",
            "Hôm nay, ngày 05 tháng 3 năm 2026, tại Thành phố Ví Dụ.",
            "Điều 1. Nội dung hợp tác",
        ]
    )
    with_parties = "\n".join(
        [
            "THỎA THUẬN HỢP TÁC NGHIÊN CỨU",
            "BÊN A:",
            "Công ty TNHH Demo Sao Mai",
            "BÊN B:",
            "Công ty Cổ phần Demo An Bình",
            "Điều 1. Nội dung hợp tác",
        ]
    )
    assert ContractReader().recognise(doc(without_parties)) is False
    assert ContractReader().recognise(doc(with_parties)) is True


def test_described_role_is_the_descriptive_role_not_the_letter() -> None:
    paper = "\n".join(
        [
            "HỢP ĐỒNG THI CÔNG",
            "Bên A (Bên giao thầu):",
            "Công ty TNHH Demo Nam Hà",
            f"Mã số thuế: {TAX_SELLER}",
            "Bên B:",
            "Công ty TNHH Demo Bắc Hà",
            f"Mã số thuế: {TAX_BUYER}",
        ]
    )
    roles = {item.index: str(item.value) for item in read_fields(paper) if item.name == PARTY_ROLE}
    assert roles[0] == "Bên giao thầu"
    assert roles[1] == "Bên B"


def test_quoted_given_role_is_the_role_without_quotes() -> None:
    paper = "\n".join(
        [
            "HỢP ĐỒNG BẢO MẬT",
            "Bên A:",
            "Công ty TNHH Demo Sao Mai",
            'Công ty Cổ phần Demo An Bình (sau đây gọi là "Bên B")',
        ]
    )
    fields = read_fields(paper)
    assert str(next(i for i in fields if i.name == PARTY_ROLE and i.index == 1).value) == "Bên B"
    assert party_names(fields)[1] == "Công ty Cổ phần Demo An Bình"


def test_vat_remark_after_the_label_does_not_stop_the_total() -> None:
    paper = "Tổng giá trị hợp đồng (đã bao gồm VAT) là 500.000.000 đồng."
    value = by_name(read_fields(paper), CONTRACT_VALUE)
    assert value is not None and value.value == Decimal("500000000")
    assert value.level is FieldLevel.SURE


def test_subtotal_vat_and_total_give_the_total() -> None:
    paper = "\n".join(
        [
            "Tạm tính: 80.000.000 đồng",
            "Thuế GTGT 10%: 8.000.000 đồng",
            "Tổng giá trị hợp đồng (đã bao gồm VAT): 88.000.000 đồng",
        ]
    )
    value = by_name(read_fields(paper), CONTRACT_VALUE)
    assert value is not None and value.value == Decimal("88000000")
    assert value.level is FieldLevel.SURE


def test_two_different_labelled_totals_are_check() -> None:
    paper = "\n".join(
        [
            "Tổng giá trị hợp đồng: 100.000.000 đồng.",
            "Giá trọn gói: 120.000.000 đồng.",
        ]
    )
    value = by_name(read_fields(paper), CONTRACT_VALUE)
    assert value is not None and value.level is FieldLevel.CHECK


def test_numbered_lines_in_a_labelled_payment_do_not_end_it() -> None:
    paper = "\n".join(
        [
            "Thanh toán:",
            "1. Đợt 1: 30% giá trị hợp đồng sau khi ký;",
            "2. Đợt 2: 40% khi giao hàng;",
            "3. Đợt 3: 30% sau nghiệm thu.",
        ]
    )
    payment = by_name(read_fields(paper), PAYMENT_TERMS)
    assert payment is not None
    assert "Đợt 3" in str(payment.value)


def _titled(*lines: str) -> str:
    """A paper with a contract title on its first line, so that a number in the header is read."""
    return "\n".join(["HỢP ĐỒNG MUA BÁN HÀNG HÓA", *lines])


def test_so_hd_label_and_ref_label_give_the_number() -> None:
    hd = by_name(read_fields(_titled("Số HĐ: HD.26.004/X")), CONTRACT_NUMBER)
    ref = by_name(read_fields(_titled("Ref.: NDA-2026-0098")), CONTRACT_NUMBER)
    assert hd is not None and hd.value == "HD.26.004/X"
    assert ref is not None and ref.value == "NDA-2026-0098"


def test_digits_only_number_with_a_separator_is_a_number() -> None:
    number = by_name(read_fields(_titled("Hợp đồng số: 2026-0098")), CONTRACT_NUMBER)
    assert number is not None and number.value == "2026-0098"


def test_thoi_han_of_any_short_wording_is_a_labelled_duration() -> None:
    # An object term is sure only when the contract names that object (M15-T47 review): the title
    # here is the insurance contract itself. Without it the term is to check
    # (see test_duration_terms.py).
    paper = "HỢP ĐỒNG BẢO HIỂM\nThời hạn bảo hiểm: 12 tháng."
    duration = by_name(read_fields(paper), DURATION)
    assert duration is not None and duration.value == "12 tháng"
    assert duration.level is FieldLevel.SURE


def test_term_is_cut_before_a_sentence_of_another_matter() -> None:
    paper = "Thời hạn: 36 tháng kể từ ngày ký. Giấy chứng nhận số 15 cấp ngày 10/11/2022."
    duration = by_name(read_fields(paper), DURATION)
    assert duration is not None and duration.value == "36 tháng kể từ ngày ký"


def test_english_from_and_to_give_the_period() -> None:
    paper = "The agreement runs from 6 March 2026 to 5 March 2027."
    fields = read_fields(paper)
    start = by_name(fields, START_DATE)
    end = by_name(fields, END_DATE)
    assert start is not None and start.value == date(2026, 3, 6)
    assert end is not None and end.value == date(2027, 3, 5)
    assert start.level is FieldLevel.SURE and end.level is FieldLevel.SURE


def test_english_term_in_months_is_read_as_written() -> None:
    duration = by_name(read_fields("The term of this agreement is 12 months."), DURATION)
    assert duration is not None and duration.value == "12 months"


def test_made_on_gives_the_signing_date() -> None:
    signing = by_name(
        read_fields("This contract is made on 5 March 2026 between the parties."), SIGNING_DATE
    )
    assert signing is not None and signing.value == date(2026, 3, 5)
    assert signing.level is FieldLevel.SURE


def test_bilingual_page_reads_day_first_without_a_doubt() -> None:
    paper = "Contract No.: DC-26-0098\nHà Nội, ngày 05/03/2026.\nĐiều 1. Nội dung"
    signing = by_name(read_fields(paper), SIGNING_DATE)
    assert signing is not None and signing.value == date(2026, 3, 5)
    assert signing.level is FieldLevel.SURE


def test_capitals_party_headings_without_colon_count_as_parties() -> None:
    paper = "\n".join(
        [
            "HỢP ĐỒNG QUẢNG CÁO / ADVERTISING CONTRACT",
            "I. BÊN THUÊ DỊCH VỤ",
            "Công ty TNHH Demo Nam Hà",
            f"Mã số doanh nghiệp: {TAX_SELLER}",
            "II. BÊN CUNG ỨNG DỊCH VỤ",
            "Công ty Cổ phần Demo Bắc Hà",
            f"Mã số doanh nghiệp: {TAX_BUYER}",
            "Điều 1. Giá trị hợp đồng",
        ]
    )
    assert ContractReader().recognise(doc(paper)) is True


def test_representative_line_is_no_second_party() -> None:
    paper = "\n".join(
        [
            "HỢP ĐỒNG THI CÔNG",
            "Bên B (Bên nhận thầu):",
            "Công ty TNHH Demo Bắc Hà",
            f"Mã số thuế: {TAX_BUYER}",
            "Đại diện bên B: Nguyễn Văn An. Chức vụ: Giám đốc.",
            "Điều 1. Nội dung",
        ]
    )
    assert party_names(read_fields(paper)) == {0: "Công ty TNHH Demo Bắc Hà"}


def test_a_numbered_part_heading_ends_an_article_passage() -> None:
    paper = "\n".join(
        [
            "Điều 4. Thanh toán",
            "Bên mua thanh toán một lần trong vòng 30 ngày.",
            "Mục 5. Điều khoản khác",
            "Các bên tự chịu chi phí.",
        ]
    )
    payment = by_name(read_fields(paper), PAYMENT_TERMS)
    assert payment is not None
    assert "Mục 5" not in str(payment.value)
