"""Cause C of M15-T30: a word date without "ngày" right after a date label is the issue date.

A date counts only after a date label (beside it, or after its colon). A signing, delivery,
contract or note date stays refused, with or without the word "ngày" in front of it.
"""

from __future__ import annotations

from datetime import date

import pytest

from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
HEAD_ROWS: tuple[Row, ...] = ([("Ký hiệu (Series): C26TGA", 56), ("Số (No.) 00000012", 330)],)


def _issue_date(*rows: Row) -> object | None:
    fields = fields_of(document_of([TITLE, *HEAD_ROWS, *rows]))
    item = fields.get("issue_date")
    return None if item is None else item.value


def test_word_date_beside_a_date_label_is_the_issue_date() -> None:
    assert _issue_date([("Ngày lập", 56), ("10 tháng 08 năm 2026", 176)]) == date(2026, 8, 10)


def test_word_date_after_the_colon_of_a_date_label_is_the_issue_date() -> None:
    assert _issue_date([("Ngày lập: 03 tháng 11 năm 2026", 56)]) == date(2026, 11, 3)


def test_word_date_beside_a_bare_date_label_is_the_issue_date() -> None:
    assert _issue_date([("Ngày", 300), ("02 tháng 02 năm 2026", 360)]) == date(2026, 2, 2)


@pytest.mark.parametrize(
    "label",
    ["Ký ngày", "Ngày giao hàng", "Ngày ký", "Hạn thanh toán", "Ngày hết hạn"],
)
def test_word_date_beside_a_signing_delivery_or_due_label_is_no_issue_date(label: str) -> None:
    assert _issue_date([(label, 56), ("10 tháng 08 năm 2026", 176)]) is None


def test_word_date_without_any_label_is_no_issue_date() -> None:
    assert _issue_date([("10 tháng 08 năm 2026", 176)]) is None


def test_word_date_after_a_contract_label_is_no_issue_date() -> None:
    assert (
        _issue_date([("Theo hợp đồng số 05 ngày lập", 56), ("10 tháng 08 năm 2026", 300)]) is None
    )
