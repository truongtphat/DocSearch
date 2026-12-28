"""Held-out look-alikes (M15-T43): two papers that name a contract and are not contracts.

Each names a contract by its number and has a date and an amount, with no fields and
``doc_type`` None, so a rule that fires on the words of a contract is measured as wrong.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_held_out_text import pick_topics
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

HELD_OUT: Final = Split.HELD_OUT


def _party(b: DraftBuilder, rng: random.Random, role: str) -> None:
    """A party in a plain block: its role, name, tax code (fails the checksum) and address."""
    b.line(f"{role}:")
    b.line(corpus.company_name(rng))
    b.line(f"Mã số thuế: {corpus.spaced_mst(corpus.fake_mst(rng))}")
    b.line(f"Địa chỉ: {corpus.address(rng)}")


def handover_minutes(rng: random.Random) -> Draft:
    """Minutes of handover of premises under a lease contract: two parties, articles, an amount."""
    b = DraftBuilder("handover_minutes", HELD_OUT, None)
    add_national_header(b)
    b.line("BIÊN BẢN BÀN GIAO MẶT BẰNG")
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐTM-MB")
    b.line(f"Số: {rng.randint(1, 60):02d}/BB-BG")
    b.line(
        f"Hôm nay, {written_date(signed, long_form=True).text}, các bên tiến hành bàn giao "
        "mặt bằng "
        f"theo hợp đồng thuê số {number}."
    )
    _party(b, rng, "BÊN GIAO")
    _party(b, rng, "BÊN NHẬN")
    b.line("Điều 1. Tình trạng mặt bằng")
    b.line(
        "Bên giao đã dọn sạch đồ đạc và giao lại mặt bằng, kèm chìa khóa và thiết bị ghi trong "
        "danh mục đính kèm."
    )
    b.line("Điều 2. Giá trị tài sản còn lại")
    remaining = random_vnd(rng, 3_000_000, 15_000_000)
    b.line(
        f"Giá trị tài sản còn lại được hai bên xác nhận là {vnd_text(remaining, 'đồng')}, bên nhận "
        "đã kiểm tra và đồng ý."
    )
    b.line("Điều 3. Cam kết")
    for clause in pick_topics(rng, ("records", "insurance", "safety"), 3):
        b.line(clause)
    b.line("Biên bản được lập thành hai bản có giá trị như nhau và có chữ ký của hai bên.")
    return b.build()


def extension_notice(rng: random.Random) -> Draft:
    """A notice that extends a contract for a further term, with a fee; sent to one party."""
    b = DraftBuilder("extension_notice", HELD_OUT, None)
    add_national_header(b)
    b.line(corpus.company_name(rng).upper())
    b.line(f"Số: {rng.randint(10, 99)}/TB-KD")
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐDV-GH")
    b.line("THÔNG BÁO GIA HẠN HỢP ĐỒNG")
    b.line(f"Thành phố Ví Dụ, {written_date(signed, long_form=True).text}.")
    b.line(f"Kính gửi: {corpus.company_name(rng)}.")
    b.line(
        f"Căn cứ hợp đồng số {number} ký ngày {rng.randint(1, 28):02d} tháng {rng.randint(1, 12)} "
        f"năm {signed.year - 1}, chúng tôi thông báo gia hạn hợp đồng thêm sáu tháng."
    )
    fee = random_vnd(rng, 2_000_000, 9_000_000)
    b.line(
        f"Phí gia hạn là {vnd_text(fee, 'đồng')}, đóng trước ngày hết hạn của hợp đồng hiện tại."
    )
    for clause in pick_topics(rng, ("general", "notice", "confidential", "records"), 5):
        b.line(clause)
    b.line(
        "Đề nghị quý đơn vị xác nhận bằng văn bản trong vòng bảy ngày kể từ ngày nhận thông báo."
    )
    b.line(f"Người ký: {corpus.person_name(rng)}, Giám đốc.")
    return b.build()


HELD_OUT_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    Family("handover_minutes", HELD_OUT, handover_minutes),
    Family("extension_notice", HELD_OUT, extension_notice),
)
