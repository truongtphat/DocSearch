"""Safety of the contract reader (M15-T44): when another party or a letterhead may mislead it.

Fictional names; the tax code fails its check digit on purpose.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.document_lists import CONTRACT_NUMBER, PARTY_NAME, PARTY_ROLE
from docsearch.fields.doc_type import is_contract
from tests.unit.fields.contracts.support import (
    SALE_BODY,
    SALE_PARTIES,
    TITLE_SALE,
    by_name,
    doc,
    party_names,
    read_fields,
)
from tests.unit.fields.contracts.test_reader_tables import FIRM, TAX, paper_of

# Point 2 and point 1 forms: a role of the second party, a dash before the name, and the B party
# read with no A party before it. The B-first papers give check on every value of the party.
SECOND_ONLY_B: str = paper_of("BÊN B (BÊN MUA):", FIRM, f"Mã số thuế: {TAX}")

DASH_BEFORE_NAME: str = paper_of(
    f"BÊN A - BÊN BÁN - {FIRM}",
    f"Mã số thuế: {TAX}",
    "BÊN B (BÊN MUA):",
    "Công ty Demo Hai",
)


@pytest.mark.parametrize(
    "paper", [SECOND_ONLY_B, paper_of("BÊN B:", FIRM), paper_of("BÊN MUA:", FIRM)]
)
def test_a_lone_party_that_is_not_a_is_check_on_every_value(paper: str) -> None:
    fields = read_fields(paper)
    for name in (PARTY_ROLE, PARTY_NAME):
        field = by_name(fields, name, 0)
        assert field is not None and field.level is FieldLevel.CHECK
        assert "unpaired_party" in field.reasons


def test_a_dash_before_the_name_is_read_and_party_b_stays_sure() -> None:
    fields = read_fields(DASH_BEFORE_NAME)
    role_a = by_name(fields, PARTY_ROLE, 0)
    assert role_a is not None and str(role_a.value) == "BÊN BÁN"
    assert role_a.level is FieldLevel.SURE
    assert party_names(fields) == {0: FIRM, 1: "Công ty Demo Hai"}
    role_b = by_name(fields, PARTY_ROLE, 1)
    assert role_b is not None and role_b.level is FieldLevel.SURE


@pytest.mark.parametrize(
    "letterhead",
    [
        ("CÔNG TY TNHH DEMO THƯƠNG MẠI", "Địa chỉ: Số 9 Đường Mẫu"),
        ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "CÔNG TY DEMO"),
    ],
)
def test_licence_line_above_the_number_is_never_the_contract_number(
    letterhead: tuple[str, ...],
) -> None:
    paper = paper_of(
        *letterhead,
        "GPKD số: 55/GP-SKH",
        "Số: 77/HĐ-2026",
        TITLE_SALE,
        "Thành phố Ví Dụ, ngày 05 tháng 3 năm 2026.",
        *SALE_PARTIES,
        *SALE_BODY,
    )
    assert is_contract(doc(paper))
    field = by_name(read_fields(paper), CONTRACT_NUMBER)
    assert field is not None and field.value == "77/HĐ-2026"
    assert field.level is FieldLevel.SURE


def test_an_unknown_title_above_a_contract_title_is_still_refused() -> None:
    paper = paper_of("BẢNG KÊ THEO DÕI: ĐỢT 5", TITLE_SALE, *SALE_PARTIES, *SALE_BODY)
    assert not is_contract(doc(paper))
