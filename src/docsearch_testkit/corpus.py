"""Fictional document content for set A.

All names, addresses and codes are invented (public repository). Tax codes (MST) are
generated to fail the official checksum. Every function takes a seeded
``random.Random`` and never touches the global random state.
"""

from __future__ import annotations

import random
import unicodedata

MAX_LINE_CHARS = 80
_MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)

COMPANY_PREFIXES = ("Công ty TNHH ", "Công ty Cổ phần ", "Công ty TNHH MTV ")
COMPANY_PARTS = (
    "Mẫu Thử",
    "Ánh Dương Demo",
    "Sao Mai Giả Lập",
    "Hoa Đăng Thử Nghiệm",
    "Biển Xanh Mẫu",
    "Núi Tím Demo",
    "Suối Ngọc Giả Lập",
    "Đại Bàng Thử",
    "Hồ Gươm Demo",
    "Trúc Xanh Mẫu",
    "Ngân Hà Giả Định",
    "Bình Minh Demo",
)
EN_COMPANIES = (
    "Demo Trading Co., Ltd.",
    "Sample Harbor Ltd.",
    "Fictional Pine Holdings Ltd.",
    "Placeholder Logistics JSC",
    "Test Valley Partners Ltd.",
)
FAMILY_NAMES = (
    "Nguyễn",
    "Trần",
    "Lê",
    "Phạm",
    "Hoàng",
    "Phan",
    "Vũ",
    "Đặng",
    "Bùi",
    "Đỗ",
    "Ngô",
    "Dương",
)
MIDDLE_NAMES = ("Văn", "Thị", "Hữu", "Minh", "Ngọc", "Thanh")
GIVEN_NAMES = (
    "Đức",
    "Hồng Nhung",
    "An",
    "Ánh",
    "Bảo",
    "Hương",
    "Khánh",
    "Linh",
    "Quang",
    "Thảo",
    "Tuấn",
    "Đào",
    "Mai",
    "Hiếu",
)
STREETS = ("Đường Mẫu", "Đường Demo", "Đường Thử Nghiệm")
WARDS = ("Phường Thử Nghiệm", "Phường Giả Lập", "Xã Mẫu")
DISTRICTS = ("Quận Demo", "Huyện Mẫu")
CITY = "Thành phố Ví Dụ"

# Each pair is one word split by a hyphen across two lines (at most one per page).
HYPHEN_PAIRS = (
    (
        "Bên B có trách nhiệm thanh to-",
        "án đầy đủ trong vòng 30 ngày kể từ ngày nhận hóa đơn.",
    ),
    (
        "Hai bên thống nhất bàn giao mặt bằng đúng hạn và kiểm tra hiện trạng nh-",
        "à theo biên bản có ký xác nhận.",
    ),
    (
        "Báo cáo này được lập theo chuẩn mực kế to-",
        "án hiện hành của đơn vị.",
    ),
    (
        "Please review the attach-",
        "ed invoice before the end of the month.",
    ),
)

# Every Vietnamese vowel with every tone, plus đ/Đ, in lower and upper case.
COVERAGE_LINES = (
    "Bảng chữ cái: à á ả ã ạ ă ằ ắ ẳ ẵ ặ â ầ ấ ẩ ẫ ậ è é ẻ ẽ ẹ",
    "ê ề ế ể ễ ệ ì í ỉ ĩ ị ò ó ỏ õ ọ ô ồ ố ổ ỗ ộ ơ ờ ớ ở ỡ ợ ù ú ủ ũ ụ",
    "ư ừ ứ ử ữ ự ỳ ý ỷ ỹ ỵ đ",
    "HOA CHU CAI: À Á Ả Ã Ạ Ă Ằ Ắ Ẳ Ẵ Ặ Â Ầ Ấ Ẩ Ẫ Ậ È É Ẻ Ẽ Ẹ Ê Ề Ế Ể Ễ Ệ",
    "Ì Í Ỉ Ĩ Ị Ò Ó Ỏ Õ Ọ Ô Ồ Ố Ổ Ỗ Ộ Ơ Ờ Ớ Ở Ỡ Ợ Ù Ú Ủ Ũ Ụ Ư Ừ Ứ Ử Ữ Ự Ỳ Ý Ỷ Ỹ Ỵ Đ",
)

YEAR_CHOICES = (2021, 2022, 2023, 2024)
AMOUNT_FORMATS = ("plain", "dot", "comma", "dot_dong", "dot_vnd")
DATE_FORMATS = ("slash", "dash", "dot", "iso", "words")


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def company_name(rng: random.Random) -> str:
    """Return a fictional Vietnamese company name."""
    return rng.choice(COMPANY_PREFIXES) + rng.choice(COMPANY_PARTS)


def person_name(rng: random.Random) -> str:
    """Return a fictional Vietnamese person name."""
    parts = (rng.choice(FAMILY_NAMES), rng.choice(MIDDLE_NAMES), rng.choice(GIVEN_NAMES))
    return " ".join(parts)


def address(rng: random.Random) -> str:
    """Return a fictional address."""
    number = rng.randint(1, 199)
    return f"Số {number} {rng.choice(STREETS)}, {rng.choice(WARDS)}, {rng.choice(DISTRICTS)}"


def fake_mst(rng: random.Random) -> str:
    """Return a 10-digit tax code (MST) that deliberately FAILS the official checksum.

    The official rule weights digits 1-9 and derives ``check = 10 - (sum % 11)``; a real
    MST has ``check`` in 0-9 equal to digit 10. Real-looking codes could belong to real
    companies, so the generator makes digit 10 differ from ``check`` (when ``check`` is
    9 or less). When ``check`` is 10 or more no digit is valid, so any digit works.
    """
    digits = [rng.randint(0, 9) for _ in range(9)]
    check = 10 - (sum(d * w for d, w in zip(digits, _MST_WEIGHTS, strict=True)) % 11)
    last = rng.randint(0, 9) if check >= 10 else (check + 1) % 10
    return "".join(str(d) for d in digits) + str(last)


def spaced_mst(mst: str) -> str:
    """Write a tax code as ``dddd ddd ddd``."""
    return f"{mst[:4]} {mst[4:7]} {mst[7:]}"


def amount(rng: random.Random) -> str:
    """Return a money amount in a randomly chosen format (7 or 8 digits)."""
    value = rng.randint(1_000, 99_999) * 1_000
    fmt = rng.choice(AMOUNT_FORMATS)
    if fmt == "plain":
        return str(value)
    if fmt == "comma":
        return f"{value:,}"
    dotted = f"{value:,}".replace(",", ".")
    if fmt == "dot":
        return dotted
    if fmt == "dot_dong":
        return f"{dotted} đ"
    return f"{dotted} VNĐ"


def date(rng: random.Random) -> str:
    """Return a date in a randomly chosen format."""
    day = rng.randint(1, 28)
    month = rng.randint(1, 12)
    year = rng.choice(YEAR_CHOICES)
    fmt = rng.choice(DATE_FORMATS)
    if fmt == "slash":
        return f"{day:02d}/{month:02d}/{year}"
    if fmt == "dash":
        return f"{day:02d}-{month:02d}-{year}"
    if fmt == "dot":
        return f"{day:02d}.{month:02d}.{year}"
    if fmt == "iso":
        return f"{year}-{month:02d}-{day:02d}"
    return f"ngày {day:02d} tháng {month:02d} năm {year}"


def contract_code(rng: random.Random) -> str:
    """Return a contract code such as ``HĐ-2024/015``."""
    return f"HĐ-{rng.choice(YEAR_CHOICES)}/{rng.randint(1, 999):03d}"


def invoice_number(rng: random.Random) -> str:
    """Return a 7-digit invoice number such as ``0001234``."""
    return f"{rng.randint(1, 9999):07d}"


def hyphen_pair(rng: random.Random) -> list[str]:
    """Return one hyphen-split word as two lines."""
    return list(rng.choice(HYPHEN_PAIRS))


def _contract(rng: random.Random) -> list[str]:
    kind = rng.choice(("THUÊ NHÀ", "MUA BÁN"))
    party_b = company_name(rng)
    lines = [
        f"HỢP ĐỒNG {kind}",
        f"Số: {contract_code(rng)}",
        f"Ngày ký: {date(rng)}",
        f"Bên A: {company_name(rng)}",
        f"Địa chỉ: {address(rng)}",
        f"MST: {spaced_mst(fake_mst(rng))}",
        f"Đại diện: {person_name(rng)} - Giám đốc",
        f"Bên B: {party_b}",
        f"Đại diện: {person_name(rng)} - Giám đốc",
        "Điều 1. Đối tượng hợp đồng",
        f"Bên A đồng ý cho Bên B {kind.lower()} tài sản nêu tại điều này.",
        f"Giá thuê/mua: {amount(rng)} mỗi tháng, chưa bao gồm thuế.",
        "Điều 2. Thanh toán",
        f"Thời hạn thanh toán đợt đầu: {date(rng)}.",
        *hyphen_pair(rng),
        "Điều 3. Điều khoản chung",
        "Hợp đồng được lập thành 02 bản có giá trị pháp lý như nhau.",
        "Each party keeps one original copy of this agreement.",
        "ĐẠI DIỆN BÊN A                      ĐẠI DIỆN BÊN B",
    ]
    return lines


def _invoice(rng: random.Random) -> list[str]:
    lines = [
        "HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        f"Ký hiệu: C24TMD   Số hóa đơn: {invoice_number(rng)}",
        f"Ngày lập: {date(rng)}",
        f"Đơn vị bán hàng: {company_name(rng)}",
        f"Mã số thuế: {fake_mst(rng)}",
        f"Địa chỉ: {address(rng)}",
        f"Khách hàng: {person_name(rng)}",
        "STT  Diễn giải                   SL   Thành tiền",
    ]
    for index in range(rng.randint(2, 5)):
        qty = rng.randint(1, 9)
        lines.append(f"{index + 1}    Dịch vụ tư vấn mẫu {index + 1}    x{qty}   {amount(rng)}")
    lines.extend(
        [
            f"Tổng tiền thanh toán: {amount(rng)}",
            "Số tiền bằng chữ: Một triệu năm trăm nghìn đồng.",
            f"Thanh toán bằng chuyển khoản, hạn {date(rng)}.",
            *hyphen_pair(rng),
            "Người mua hàng                      Người bán hàng",
        ]
    )
    return lines


def _report(rng: random.Random) -> list[str]:
    quarter = rng.randint(1, 4)
    year = rng.choice(YEAR_CHOICES)
    lines = [
        f"BÁO CÁO TÀI CHÍNH QUÝ {quarter}/{year}",
        f"Đơn vị: {company_name(rng)}",
        f"Ngày hoàn thành: {date(rng)}",
        "I. TÌNH HÌNH HOẠT ĐỘNG",
        f"Doanh thu thuần: {amount(rng)}",
        f"Lợi nhuận sau thuế: {amount(rng)}",
        f"Tăng trưởng doanh thu so với cùng kỳ: {rng.randint(1, 30)}.{rng.randint(0, 9)}%",
        "II. CHI PHÍ",
        f"Chi phí nhân sự: {amount(rng)}",
        f"Chi phí vận hành: {amount(rng)}",
        "Operating expenses remained within the approved budget this quarter.",
        "III. KẾ HOẠCH",
        f"Người phụ trách kế hoạch: {person_name(rng)}",
        f"Trụ sở: {address(rng)}",
        *hyphen_pair(rng),
        "Quarterly KPI summary: revenue, margin and cash flow reviewed.",
    ]
    return lines


def _letter_en(rng: random.Random) -> list[str]:
    company = rng.choice(EN_COMPANIES)
    lines = [
        f"Date: {date(rng)}",
        f"{company}",
        f"Attention: {person_name(rng)}",
        "Dear Sir or Madam,",
        "We write to confirm the payment schedule agreed during our last meeting.",
        f"The first instalment of {amount(rng)} is due on {date(rng)}.",
        "Please contact our accounts department if any figure differs from your records.",
        *hyphen_pair(rng),
        "Thank you for your continued cooperation and prompt attention to this matter.",
        "Sincerely,",
        "Accounts Department",
    ]
    return lines


def _memo_mixed(rng: random.Random) -> list[str]:
    lines = [
        "BIÊN BẢN GHI NHỚ / MEMORANDUM",
        f"Kính gửi: {person_name(rng)}",
        f"From: {company_name(rng)}",
        f"Subject: Thanh toán hóa đơn số {invoice_number(rng)}",
        f"Ngày: {date(rng)}",
        "Nội dung: các bên xác nhận số tiền còn lại là " + amount(rng) + ".",
        "The parties confirm the outstanding balance and the payment method.",
        f"Mã hợp đồng tham chiếu: {contract_code(rng)}",
        *hyphen_pair(rng),
        "Vui lòng phản hồi trước ngày " + date(rng) + ". Thank you.",
    ]
    return lines


_TEMPLATES = {
    "contract": _contract,
    "invoice": _invoice,
    "report": _report,
    "letter_en": _letter_en,
    "memo_mixed": _memo_mixed,
}


def document_lines(doc_type: str, rng: random.Random, *, coverage: bool = True) -> list[str]:
    """Return the already-wrapped body lines of one page for ``doc_type``.

    With ``coverage`` (the default) the coverage block (all Vietnamese vowels with all tones)
    comes first. The template draws from ``rng`` either way, so the other lines are the same
    with or without the block. Lines are never wrapped by the renderer, so the truth equals the
    rendered lines.
    """
    template = _TEMPLATES.get(doc_type)
    if template is None:
        raise ValueError(f"unknown doc type: {doc_type}")
    block = COVERAGE_LINES if coverage else ()
    lines = [_nfc(line) for line in (*block, *template(rng))]
    too_long = [line for line in lines if len(line) > MAX_LINE_CHARS]
    if too_long:
        raise ValueError(f"template line longer than {MAX_LINE_CHARS} chars")
    return lines
