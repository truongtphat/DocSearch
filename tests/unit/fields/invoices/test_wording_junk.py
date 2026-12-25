"""Cause junk of M15-T30 fix round: marks in front of the amount in words ("_ mười lăm triệu")
are not part of the words; the words themselves are read as before.
"""

from __future__ import annotations

import pytest

from tests.unit.fields.invoices.page_builder import document_of, fields_of
from tests.unit.fields.invoices.test_totals import _totals_rows


@pytest.mark.parametrize("mark", ["_", "-", "|", "*"])
def test_marks_before_the_words_are_not_part_of_the_amount_in_words(mark: str) -> None:
    words = f"Số tiền viết bằng chữ: {mark} Mười lăm triệu đồng chẵn."
    value = fields_of(document_of(_totals_rows(words=words)))["amount_in_words"].value
    assert value == "Mười lăm triệu đồng chẵn"


def test_mark_at_the_start_of_a_wrapped_line_is_not_part_of_the_words() -> None:
    rows = _totals_rows(words="Số tiền viết bằng chữ: Mười lăm triệu")
    rows.append([("_ đồng chẵn.", 50)])
    value = fields_of(document_of(rows))["amount_in_words"].value
    assert value == "Mười lăm triệu đồng chẵn"
