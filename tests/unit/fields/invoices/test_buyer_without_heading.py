"""Cause of M15-T30 fix round, item 4: a buyer with no heading. Below a seller letterhead that has
its own tax code, the neutral label "Tên đơn vị" starts the buyer's block: its name, and the next
tax code is the buyer's code. Sure only when both are there and one block stands on the page.

Traps: the seller's own "Tên đơn vị" (above its own code) starts nothing; a bank line
"Đơn vị thụ hưởng" is no buyer; two blocks give check.
"""

from __future__ import annotations

from docsearch.domain.document_fields import FieldLevel
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
SELLER: tuple[Row, ...] = (
    [("Công ty TNHH Vận tải Đồi Thông", 66)],
    [("Mã số thuế", 66), ("7004545960", 176)],
)
ITEMS: tuple[Row, ...] = (
    [("STT Tên hàng hóa, dịch vụ", 50), ("Thành tiền", 400)],
    [("1 Hàng hóa mẫu", 50), ("100 000", 400)],
)
TOTALS: tuple[Row, ...] = (
    [("Cộng tiền hàng", 56), ("100 000", 420)],
    [("Tiền thuế GTGT", 56), ("10 000", 420)],
    [("Tổng cộng tiền thanh toán", 56), ("110 000", 420)],
)


def _buyer_rows(name: str, code: str) -> list[Row]:
    return [
        [("Tên đơn vị", 66), (name, 176)],
        [("Mã số thuế", 66), (code, 176)],
    ]


def _page(*blocks: list[Row]) -> list[Row]:
    rows: list[Row] = [TITLE, *SELLER]
    for block in blocks:
        rows.extend(block)
    rows.extend(ITEMS)
    rows.extend(TOTALS)
    return rows


def test_neutral_label_below_the_seller_starts_the_buyer_block() -> None:
    fields = fields_of(document_of(_page(_buyer_rows("Công ty CP Suối Bạc", "5438801194"))))
    assert fields["buyer_name"].value == "Công ty CP Suối Bạc"
    assert fields["buyer_tax_code"].value == "5438801194"
    assert fields["buyer_name"].level is FieldLevel.SURE
    # The fictional code fails the tax checksum, which keeps it check by the usual rule.
    assert fields["buyer_tax_code"].level is FieldLevel.CHECK


def test_the_sellers_own_neutral_label_above_its_code_is_no_buyer() -> None:
    rows: list[Row] = [TITLE, [("Tên đơn vị", 66), ("Công ty TNHH Vận tải Đồi Thông", 176)]]
    rows.extend(SELLER)
    rows.extend(ITEMS)
    rows.extend(TOTALS)
    fields = fields_of(document_of(rows))
    assert "buyer_name" not in fields
    assert "buyer_tax_code" not in fields


def test_bank_line_with_the_beneficiary_is_no_buyer() -> None:
    rows = _page([[("Đơn vị thụ hưởng", 66), ("Công ty CP Suối Bạc", 176)]])
    fields = fields_of(document_of(rows))
    assert "buyer_name" not in fields


def test_two_such_blocks_give_check_only() -> None:
    fields = fields_of(
        document_of(
            _page(
                _buyer_rows("Công ty CP Suối Bạc", "5438801194"),
                _buyer_rows("Công ty CP Núi Trăng", "7443000362"),
            )
        )
    )
    assert fields["buyer_name"].level is FieldLevel.CHECK
    assert fields["buyer_tax_code"].level is FieldLevel.CHECK


def test_a_block_without_its_code_gives_check_for_the_name() -> None:
    rows = _page([[("Tên đơn vị", 66), ("Công ty CP Suối Bạc", 176)]])
    fields = fields_of(document_of(rows))
    assert fields["buyer_name"].value == "Công ty CP Suối Bạc"
    assert fields["buyer_name"].level is FieldLevel.CHECK
