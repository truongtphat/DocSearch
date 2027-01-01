"""The subject of a contract is the title and opening lines that name a kind of contract; it is
matched by whole words, and a line that refers to another paper is not the subject (M15-T47)."""

from __future__ import annotations

from docsearch.fields.contracts.context import build_context, contract_subject
from tests.unit.fields.contracts.support import doc


def _subject(*lines: str) -> str:
    return contract_subject(build_context(doc("\n".join(lines))))


def test_title_names_the_subject() -> None:
    assert "mua ban" in _subject("HỢP ĐỒNG MUA BÁN HÀNG HÓA", "Điều 1. Đối tượng")


def test_reference_to_another_contract_is_not_the_subject() -> None:
    subject = _subject(
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
        "Căn cứ hợp đồng bảo hiểm số 12/2025, các bên thống nhất ký hợp đồng này.",
        "Điều 1. Đối tượng",
    )
    assert "bao hiem" not in subject
    assert "mua ban" in subject


def test_theo_hop_dong_line_is_not_the_subject() -> None:
    subject = _subject(
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA",
        "Theo hợp đồng bảo trì số 07/2024 đã ký, các bên thống nhất.",
        "Điều 1. Đối tượng",
    )
    assert "bao tri" not in subject


def test_kind_word_must_stand_as_a_whole_word() -> None:
    subject = _subject("Bảng kê các agreements đã nhận", "Điều 1. Đối tượng")
    assert subject == ""


def test_lines_after_the_first_article_are_not_the_subject() -> None:
    subject = _subject("HỢP ĐỒNG MUA BÁN", "Điều 1. Đối tượng", "Hợp đồng bảo hiểm có hiệu lực.")
    assert "bao hiem" not in subject
