"""Look-alike documents of the gate set (M15-T21): a quotation and a debt reconciliation.

Both cite a contract by its number or talk about one, but neither is a contract: they carry no
fields and their ``doc_type`` is None. The quotation is the trap of a price that is not a value.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_gate_text import GATE_CLOSING_VI, pick_vi_clauses
from docsearch_testkit.contract_parts import (
    Draft,
    DraftBuilder,
    contract_number,
    random_vnd,
    vnd_text,
)
from docsearch_testkit.field_truth import Split

QUOTE_ITEMS: Final = (
    "Bản vẽ kỹ thuật và khuôn mẫu",
    "Dụng cụ cắt gọt chuyên dụng",
    "Vật tư phụ và phụ kiện lắp ráp",
)


def quotation(rng: random.Random) -> Draft:
    """A quotation that refers to a contract by number; prices, but no contract value."""
    b = DraftBuilder("gt_quotation", Split.GATE, None)
    b.line("BÁO GIÁ")
    b.line(f"Số: {rng.randint(1, 99):02d}/BG-2026")
    b.line(f"Kính gửi: {corpus.company_name(rng)}")
    b.line(f"Thành phố Ví Dụ, ngày {rng.randint(1, 28):02d} tháng 2 năm 2026.")
    for position, item in enumerate(rng.sample(QUOTE_ITEMS, 3), start=1):
        price = random_vnd(rng, 40_000, 900_000)
        quantity = rng.randint(2, 60)
        b.line(f"{position}. {item}: số lượng {quantity} bộ, đơn giá {vnd_text(price, 'đồng')}.")
    number = contract_number(rng, 2026, "HĐMB-SM")
    b.line(
        "Báo giá có hiệu lực trong ba mươi ngày. Nếu hai bên ký hợp đồng số "
        f"{number} thì đơn giá trên áp dụng cho các đơn hàng thuộc hợp đồng đó."
    )
    for clause in pick_vi_clauses(rng, 3):
        b.line(clause)
    b.line("Rất mong nhận được phản hồi của quý khách.")
    return b.build()


def debt_minutes(rng: random.Random) -> Draft:
    """A debt reconciliation that cites an earlier contract; it states balances, not a value."""
    b = DraftBuilder("gt_debt_minutes", Split.GATE, None)
    b.line("BIÊN BẢN ĐỐI CHIẾU CÔNG NỢ")
    number = contract_number(rng, 2025, "HĐMB-TNX")
    b.line(
        f"Căn cứ hợp đồng số {number} và các đơn đặt hàng liên quan, hai bên đối chiếu công nợ "
        "đến hết ngày 31 tháng 12 năm 2026."
    )
    b.line(f"Bên A: {corpus.company_name(rng)}.")
    b.line(f"Bên B: {corpus.company_name(rng)}.")
    book = random_vnd(rng, 50_000_000, 400_000_000)
    confirmed = book - random_vnd(rng, 0, 9_000_000)
    b.line(f"Số dư theo sổ sách của bên A: {vnd_text(book, 'đồng')}.")
    b.line(f"Số dư bên B xác nhận: {vnd_text(confirmed, 'đồng')}.")
    for clause in pick_vi_clauses(rng, 2):
        b.line(clause)
    b.line(GATE_CLOSING_VI)
    return b.build()
