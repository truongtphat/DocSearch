"""Usual forms and near misses of the contract reader (M15-T44), one table per class of wording.

Each table row is a form that papers of the same kind use. The names, places and wordings are
fictional and are not the names of the testkit: a rule that works on these forms works on
papers nobody here has seen. A near miss must give no value, or a value at level ``check``.
Tax codes are fictional and fail the check digit on purpose.
"""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.document_lists import (
    CONTRACT_NUMBER,
    PARTY_ROLE,
    SIGNING_DATE,
)
from tests.unit.fields.contracts.support import (
    by_name,
    party_names,
    party_roles,
    read_fields,
)

TAX: str = "1234567890"  # fails the check digit on purpose
TITLE: str = "HỢP ĐỒNG MUA BÁN HÀNG HÓA"
FIRM: str = "Công ty TNHH Tân Phát Demo"

# Step 2: the role of a heading, in every order and with every joint. The role is the descriptive
# one without the letter; a letter alone stays the role.
ROLE_FORMS: tuple[tuple[str, str], ...] = (
    ("BÊN A (BÊN BÁN):", "BÊN BÁN"),
    ("BÊN BÁN (Bên A):", "BÊN BÁN"),
    ("BÊN A - BÊN BÁN:", "BÊN BÁN"),
    ("BÊN CHO THUÊ - Bên A:", "BÊN CHO THUÊ"),
    (f"BÊN A - BÊN BÁN: {FIRM}", "BÊN BÁN"),
    ("Bên A/Bên bán:", "Bên bán"),
    ("Bên A là bên bán:", "bên bán"),
    ("Bên cung cấp dịch vụ / Service provider (Bên A):", "Bên cung cấp dịch vụ / Service provider"),
    ("BÊN CHO VAY (LENDER):", "BÊN CHO VAY (LENDER)"),
    ("Party A (service provider) / Bên cung ứng:", "Party A (service provider)"),
    ("Bên B:", "Bên B"),
    ("NHÀ TƯ VẤN / CONSULTANT (Bên B):", "NHÀ TƯ VẤN / CONSULTANT"),
    ("CHỦ ĐẦU TƯ (BÊN A):", "CHỦ ĐẦU TƯ"),
    ("Nhà cung cấp (Bên A):", "Nhà cung cấp"),
    ("Khách hàng (Bên B):", "Khách hàng"),
    ("Chủ đầu tư (sau đây gọi là Bên A):", "Chủ đầu tư"),
    ("BÊN A (THE SELLER):", "THE SELLER"),
    ("BÊN A: (Bên bán)", "Bên bán"),
    ("CHỦ ĐẦU TƯ:", "CHỦ ĐẦU TƯ"),
    ("KHÁCH HÀNG:", "KHÁCH HÀNG"),
)

# A role heading that holds a part which is neither a role nor a letter gives no sure role.
UNCLEAR_ROLE_FORMS: tuple[str, ...] = (
    "BÊN A (Huyện Mẫu):",
    "BÊN A (BÊN BÁN, BÊN MUA):",
    "Bên A có trách nhiệm giao hàng:",
    "Bên A có quyền yêu cầu:",
    "BÊN A (BÊN BÁN HÀNG VÀ CUNG CẤP DỊCH VỤ KỸ THUẬT):",
    "BÊN A (ABC GROUP):",
    "BÊN A - DEMO CORP:",
    "BÊN A (GPKD 123):",
    "BÊN A (goi tat):",
    "BÊN A/B:",
)

# The first party of every paper below is a fictional contractor with no letter, so that the party
# read under test is not the lone party B (check by design, see the lone party B table test).
A_PARTY: tuple[str, ...] = (
    "ĐƠN VỊ THI CÔNG:",
    "Công ty TNHH Hạ Long Demo",
    "Mã số thuế: 1234567890",
)

# Step 3: a party in one sentence, with the name before ", địa chỉ" and the descriptive role.
SENTENCE_FORMS: tuple[tuple[str, str, str], ...] = (
    (
        "Công ty TNHH Tân Phát Demo, địa chỉ Số 12 Đường Demo, Phường Thử, (sau đây gọi "
        'là "Bên mua" hoặc "Bên B").',
        "Công ty TNHH Tân Phát Demo",
        "Bên mua",
    ),
    (
        'Công ty Cổ phần Hải Yến Demo, địa chỉ Số 5 Đường Thử Nghiệm (gọi tắt là "Bên '
        'mua", Bên B).',
        "Công ty Cổ phần Hải Yến Demo",
        "Bên mua",
    ),
    (
        'Công ty TNHH Gió Biển Demo, địa chỉ Số 8 Đường Mẫu, sau đây gọi là "Bên bán" '
        'hoặc "Bên A".',
        "Công ty TNHH Gió Biển Demo",
        "Bên bán",
    ),
    (
        "Công ty Cổ phần Hải Yến Demo, địa chỉ Số 5 Đường Thử Nghiệm,\nPhường Demo, (sau "
        'đây gọi là "Bên mua").',
        "Công ty Cổ phần Hải Yến Demo",
        "Bên mua",
    ),
    (
        "Công ty TNHH Gió Biển Demo, địa chỉ Số 8\nĐường Mẫu, Quận Thử,\n(sau đây gọi là "
        '"Bên bán" hoặc "Bên A").',
        "Công ty TNHH Gió Biển Demo",
        "Bên bán",
    ),
    (
        "Công ty TNHH Tân Phát Demo, do ông Lê Văn Demo, Giám đốc, đại diện (sau đây gọi "
        'là "Bên A").',
        "Công ty TNHH Tân Phát Demo",
        "Bên A",
    ),
    (
        'Công ty TNHH Hải Đăng Demo, địa chỉ Số 3 Đường Thử, (sau đây gọi là "Bên nhận '
        'thầu", gọi tắt là "Bên B").',
        "Công ty TNHH Hải Đăng Demo",
        "Bên nhận thầu",
    ),
    (
        'Công ty Cổ phần Tân Phú Demo, trụ sở Số 9 Đường Demo, (sau đây gọi là "Bên bán").',
        "Công ty Cổ phần Tân Phú Demo",
        "Bên bán",
    ),
    (
        'Hộ kinh doanh Demo Mộc Sơn, địa chỉ Số 7 Đường Thử, (sau đây gọi là "Bên bán").',
        "Hộ kinh doanh Demo Mộc Sơn",
        "Bên bán",
    ),
    (
        'CÔNG TY TNHH DEMO THƯƠNG MẠI, địa chỉ Số 11 Đường Thử, (sau đây gọi là "Bên bán").',
        "CÔNG TY TNHH DEMO THƯƠNG MẠI",
        "Bên bán",
    ),
    (
        'Công ty TNHH Phúc Lộc Demo, địa chỉ Số 6 Đường Demo, Phường Mẫu, (gọi là "Bên cung ứng").',
        "Công ty TNHH Phúc Lộc Demo",
        "Bên cung ứng",
    ),
    (
        'Công ty TNHH Đông Nam Demo, địa chỉ Số 2 Đường Mẫu, (sau đây gọi là "Bên mua"; '
        'viết tắt là "Bên B").',
        "Công ty TNHH Đông Nam Demo",
        "Bên mua",
    ),
)

# Near misses of the sentence: no party, or a party at level check.
SENTENCE_NEAR_MISSES: tuple[str, ...] = (
    'Công ty TNHH Gió Biển Demo, địa chỉ Số 8 Đường Mẫu.\n(sau đây gọi là "Bên bán").',
    'Công ty TNHH Tân Phát Demo, địa chỉ Số 12 Đường Demo, (sau đây gọi là "Bên A") '
    "có trách nhiệm giao hàng.",
    'Địa chỉ: Số 8 Đường Mẫu, (sau đây gọi là "Bên B").',
    'Căn cứ Hợp đồng số 12, địa chỉ Số 8 Đường Mẫu, (sau đây gọi là "Bên B").',
    'Theo đó, Công ty TNHH Demo Mẫu, địa chỉ Số 8 Đường Mẫu, (sau đây gọi là "Bên B").',
)

# Step 4: the name after the heading, below it, after a label, over two lines, before ", tax code".
NAME_FORMS: tuple[tuple[str, str], ...] = (
    (f"BÊN A:\n{FIRM}", FIRM),
    (f"BÊN A: {FIRM}", FIRM),
    (f"BÊN A:\nTên đơn vị: {FIRM}", FIRM),
    ("BÊN A:\nTên công ty: Công ty Cổ phần Hải Yến Demo", "Công ty Cổ phần Hải Yến Demo"),
    ("BÊN A:\nĐơn vị: Công ty TNHH Gió Biển Demo", "Công ty TNHH Gió Biển Demo"),
    ("BÊN A:\nTên doanh nghiệp: Công ty TNHH Hải Đăng Demo", "Công ty TNHH Hải Đăng Demo"),
    ("BÊN A:\nCÔNG TY TNHH TÂN PHÁT\nDEMO HẢI YẾN", "CÔNG TY TNHH TÂN PHÁT DEMO HẢI YẾN"),
    (f"BÊN A:\n{FIRM}, MST: {TAX}", FIRM),
    (f"BÊN A:\n{FIRM}, tax code / MST: {TAX}", FIRM),
    (f"BÊN A:\nCông ty TNHH Tân Phát\nDemo, tax code / MST: {TAX}", FIRM),
    (
        "BÊN A:\nCông ty TNHH Thiên Long Demo Ltd., tax code / MST: 1234567890",
        "Công ty TNHH Thiên Long Demo Ltd.",
    ),
    (
        f"CÔNG TY CỔ PHẦN DEMO HẢI YẾN\nBÊN A:\n{FIRM}\nMã số thuế: {TAX}",
        FIRM,
    ),
)

# Near misses of the name: an address, a text with an open bracket, a letterhead alone.
NAME_NEAR_MISSES: tuple[str, ...] = (
    "BÊN A:\nHuyện Mẫu",
    f"BÊN A:\n{FIRM} (chi nhánh",
    "BÊN A:\nĐịa chỉ: Số 8 Đường Mẫu",
)

# Step 6: the number of the contract, above the title or below it, with a label of one or more
# words.
NUMBER_FORMS: tuple[tuple[str, str, bool], ...] = (
    ("Mã số hợp đồng: 12/2026/HĐMB-DEMO", "12/2026/HĐMB-DEMO", False),
    ("Mã hợp đồng vận tải: 69/2026/VTHD-TV", "69/2026/VTHD-TV", False),
    ("Mã số hồ sơ vay: 560/2026/HDV-TC", "560/2026/HDV-TC", False),
    ("Contract No. / Mã số hợp đồng: 006/2026/BT-EN", "006/2026/BT-EN", False),
    ("Contract No.: PC-26-0031", "PC-26-0031", False),
    ("Số: 12/2026/HĐMB-DEMO", "12/2026/HĐMB-DEMO", True),
    ("                    Số: 12/2026/HĐMB-DEMO", "12/2026/HĐMB-DEMO", True),
    ("Mã số hợp đồng: 2026-0098", "2026-0098", True),
    ("Contract No. / Mã số hợp đồng: 006/2026/BT-EN", "006/2026/BT-EN", True),
)

# Near misses of the number: a licence or a law above the title, a number in the body.
NUMBER_NEAR_MISSES: tuple[str, ...] = (
    "Giấy phép kinh doanh số 12/2020/GP-DEMO",
    "Luật số 91/2015/QH13",
    "Số tài khoản: 0011-2233 tại Ngân hàng Demo",
)

# Step 7: the signing date, a place and a date, or a line that names the signing.
SIGNING_FORMS: tuple[tuple[str, date], ...] = (
    ("Thị xã Demo, 27/05/2026.", date(2026, 5, 27)),
    ("Date of signing / Ngày ký: 23/08/2025.", date(2025, 8, 23)),
    ("Ngày ký: 23/08/2025", date(2025, 8, 23)),
    ("Thực hiện ký kết ngày 09 tháng 1 năm 2026.", date(2026, 1, 9)),
)

# Near misses of the signing date: a date of a law, a licence, an authorisation or a contract.
SIGNING_NEAR_MISSES: tuple[str, ...] = (
    "Giấy phép kinh doanh số 12 cấp ngày 04/06/2020.",
    "Căn cứ Luật Đầu tư số 61/2020/QH14 ngày 17 tháng 6 năm 2020.",
    "Giấy ủy quyền số 03/GUQ-DT ngày 12/02/2025.",
    "Hợp đồng số 14/2025/HĐMB-VT ký ngày 28/09/2025.",
    "Biên bản khảo sát ngày 16/08/2026.",
)


def paper_of(*lines: str) -> str:
    return "\n".join(lines)


@pytest.mark.parametrize(("heading", "role"), ROLE_FORMS)
def test_role_of_a_heading_is_the_descriptive_role(heading: str, role: str) -> None:
    fields = read_fields(paper_of(*A_PARTY, heading, FIRM, f"Mã số thuế: {TAX}"))
    field = by_name(fields, PARTY_ROLE, 1)
    assert field is not None and str(field.value) == role
    assert field.level is FieldLevel.SURE


@pytest.mark.parametrize("heading", UNCLEAR_ROLE_FORMS)
def test_a_partly_known_heading_gives_no_sure_role(heading: str) -> None:
    fields = read_fields(paper_of(heading, FIRM))
    field = by_name(fields, PARTY_ROLE)
    assert field is None or field.level is FieldLevel.CHECK
    assert field is None or "role_unclear" in field.reasons


@pytest.mark.parametrize(("sentence", "name", "role"), SENTENCE_FORMS)
def test_party_in_one_sentence_gives_its_name_and_its_descriptive_role(
    sentence: str, name: str, role: str
) -> None:
    fields = read_fields(paper_of(*A_PARTY, sentence, f"Mã số thuế: {TAX}"))
    assert party_names(fields)[1] == name
    assert party_roles(fields)[1] == role
    field = by_name(fields, PARTY_ROLE, 1)
    assert field is not None and field.level is FieldLevel.SURE


@pytest.mark.parametrize("sentence", SENTENCE_NEAR_MISSES)
def test_a_sentence_that_is_no_party_gives_no_party_name(sentence: str) -> None:
    fields = read_fields(paper_of(sentence))
    assert party_names(fields) == {}


@pytest.mark.parametrize(("lines", "name"), NAME_FORMS)
def test_name_of_the_party_named_by_its_heading(lines: str, name: str) -> None:
    fields = read_fields(lines)
    assert party_names(fields)[0] == name
    field = by_name(fields, "party_name")
    assert field is not None and field.level is FieldLevel.SURE


@pytest.mark.parametrize("lines", NAME_NEAR_MISSES)
def test_an_address_or_an_open_bracket_is_never_a_sure_name(lines: str) -> None:
    field = by_name(read_fields(lines), "party_name")
    assert field is None or field.level is FieldLevel.CHECK


@pytest.mark.parametrize(("line", "number", "above"), NUMBER_FORMS)
def test_contract_number_above_or_below_the_title(line: str, number: str, above: bool) -> None:
    paper = paper_of(line, TITLE) if above else paper_of(TITLE, line)
    field = by_name(read_fields(paper), CONTRACT_NUMBER)
    assert field is not None and field.value == number
    assert field.level is FieldLevel.SURE


@pytest.mark.parametrize("line", NUMBER_NEAR_MISSES)
def test_a_licence_or_a_law_above_the_title_is_no_contract_number(line: str) -> None:
    field = by_name(read_fields(paper_of(line, TITLE)), CONTRACT_NUMBER)
    assert field is None or field.level is FieldLevel.CHECK


@pytest.mark.parametrize(("line", "value"), SIGNING_FORMS)
def test_signing_date_of_a_place_and_date_or_a_signing_line(line: str, value: date) -> None:
    field = by_name(read_fields(paper_of(TITLE, line)), SIGNING_DATE)
    assert field is not None and field.value == value
    assert field.level is FieldLevel.SURE


@pytest.mark.parametrize("line", SIGNING_NEAR_MISSES)
def test_a_date_of_another_paper_is_no_signing_date(line: str) -> None:
    field = by_name(read_fields(paper_of(TITLE, line)), SIGNING_DATE)
    assert field is None or field.level is FieldLevel.CHECK
