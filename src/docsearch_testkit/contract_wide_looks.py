"""Wide look-alikes (M15-T20): papers with contract words that are not contracts.

``request_extension`` is an official letter about a contract, with a contract word in its title
and the parties in blocks. ``contract_digest`` is a table of contracts in progress, with many
contract words and amounts. Each has ``doc_type`` None and no fields, so a rule that fires on the
words "hợp đồng" alone is measured as wrong.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    add_national_header,
    contract_number,
    random_date,
    random_vnd,
    vnd_text,
    written_date,
)
from docsearch_testkit.field_truth import Split


def _builder(family: str) -> DraftBuilder:
    """A builder for a paper that is not a contract: its doc_type is None."""
    return DraftBuilder(family, Split.TUNING, None)


def request_extension(rng: random.Random) -> Draft:
    """An official letter asking to extend a contract. Parties in blocks, numbered points."""
    b = _builder("request_extension")
    add_national_header(b)
    b.line("CÔNG VĂN ĐỀ NGHỊ GIA HẠN HỢP ĐỒNG")
    number = contract_number(rng, 2026, "CV-HĐ")
    b.line(f"Số: {number}")
    signed = random_date(rng, CONTRACT_YEARS)
    b.line(f"Thành phố Ví Dụ, ngày {written_date(signed, long_form=False).text}")
    b.line("Kính gửi: Ban giám đốc Công ty TNHH Demo An Bình")
    b.line(f"Bên đề nghị: {corpus.company_name(rng)}")
    b.line(f"Mã số thuế: {corpus.spaced_mst(corpus.fake_mst(rng))}")
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    b.line(
        f"Theo hợp đồng số {contract_number(rng, 2025, 'HĐMB')} đã ký ngày "
        f"{written_date(signed, long_form=False).text} còn hiệu lực đến cuối quý."
    )
    b.line("1. Đề nghị gia hạn thời gian giao hàng thêm 30 ngày kể từ ngày công văn này.")
    b.line(
        "2. Giá trị còn lại chưa thanh toán là "
        f"{vnd_text(random_vnd(rng, 9_000_000, 40_000_000), 'đồng')}, "
        "bên đề nghị sẽ thanh toán khi nhận hàng."
    )
    b.line("3. Đề nghị bên nhận phản hồi bằng văn bản trước ngày làm việc thứ năm.")
    b.line("Trân trọng cảm ơn sự hợp tác của quý công ty.")
    return b.build()


def contract_digest(rng: random.Random) -> Draft:
    """A table of contracts in progress: many contract words and amounts, no contract."""
    b = _builder("contract_digest")
    b.line("BẢNG TỔNG HỢP CÁC HỢP ĐỒNG ĐANG THỰC HIỆN")
    b.line("Kỳ báo cáo: quý 1 năm 2026")
    for index in range(1, 9):
        number = contract_number(rng, 2025, f"HĐ{index:02d}")
        value = vnd_text(random_vnd(rng, 20_000_000, 90_000_000), "đồng")
        b.line(
            f"{index}. Hợp đồng số {number}: hợp đồng mua bán, giá trị hợp đồng {value}, "
            f"đã thanh toán {rng.randint(10, 90)}%."
        )
    b.line("Ghi chú: các hợp đồng trên đang được theo dõi thanh toán và nghiệm thu.")
    b.line("Các khoản chưa thanh toán sẽ được đối chiếu trước ngày 31 tháng 3 năm 2026.")
    b.line("Lập bảng: phòng tài chính.")
    return b.build()


def signed_certificate(rng: random.Random) -> Draft:
    """A certificate that confirms a contract was signed: no kind of contract in the title."""
    b = _builder("signed_certificate")
    b.line("GIẤY XÁC NHẬN ĐÃ KÝ HỢP ĐỒNG")
    b.line(f"Số: {rng.randint(1, 99):02d}/XN-{rng.choice(CONTRACT_YEARS)}.")
    b.line(
        f"Hôm nay, ngày {written_date(random_date(rng, CONTRACT_YEARS), long_form=True).text}, "
        "phòng pháp chế xác nhận:"
    )
    b.line(
        f"Theo hợp đồng số {contract_number(rng, 2025, 'HĐMB')} "
        "đã được ký kết giữa Công ty TNHH Demo "
        "An Bình và Công ty Cổ phần Demo Sao Mai."
    )
    b.line(f"Mã số thuế: {corpus.spaced_mst(corpus.fake_mst(rng))}.")
    for index in range(1, 9):
        number = contract_number(rng, 2025, "HĐMB")
        b.line(f"{index}. Bản gốc hợp đồng số {number} được lưu tại phòng pháp chế.")
    b.line("Giấy này được lập thành hai bản, mỗi bên giữ một bản để làm căn cứ.")
    return b.build()


REQUEST_EXTENSION: Final[Family] = Family("request_extension", Split.TUNING, request_extension)
CONTRACT_DIGEST: Final[Family] = Family("contract_digest", Split.TUNING, contract_digest)
SIGNED_CERTIFICATE: Final[Family] = Family("signed_certificate", Split.TUNING, signed_certificate)
WIDE_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    REQUEST_EXTENSION,
    CONTRACT_DIGEST,
    SIGNED_CERTIFICATE,
)
