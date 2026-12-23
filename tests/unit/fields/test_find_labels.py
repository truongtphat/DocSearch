"""Label finder: the passage after a label, on the line or on the next line (M15-T05)."""

from __future__ import annotations

from docsearch.fields.base import PageText
from docsearch.fields.finders import after_label


def _values(text: str, labels: tuple[str, ...]) -> list[tuple[str, bool]]:
    page = PageText(1, text)
    hits = list(after_label(page, labels))
    for hit in hits:
        assert hit.span.end > hit.span.start
    return [(text[hit.span.start : hit.span.end], hit.on_next_line) for hit in hits]


def test_value_after_label_on_the_same_line() -> None:
    assert _values("Ngày ký: 05/03/2026\n", ("Ngày ký",)) == [("05/03/2026", False)]


def test_value_on_the_next_line_when_nothing_follows_the_label() -> None:
    text = "Địa chỉ:\n  12 Phố Ví Dụ, Thành phố Ví Dụ  \n"
    assert _values(text, ("Địa chỉ",)) == [("12 Phố Ví Dụ, Thành phố Ví Dụ", True)]


def test_label_match_ignores_accents_and_case() -> None:
    assert _values("Ma so thue: 0101234567\n", ("Mã số thuế",)) == [("0101234567", False)]
    assert _values("MS1 thue: x\n", ("MST",)) == []
    assert _values("Mst: 01\n", ("MST",)) == [("01", False)]


def test_label_must_end_at_colon_dot_space_or_line_end() -> None:
    assert _values("Bên Av: một\n", ("Bên A",)) == []
    assert _values("Bên A. Công ty\n", ("Bên A",)) == [("Công ty", False)]
    assert _values("Bên A\nCông ty\n", ("Bên A",)) == [("Công ty", True)]


def test_longest_label_wins_and_one_hit_per_place() -> None:
    text = "Mã số thuế: 0101234567\n"
    assert _values(text, ("MST", "Mã số thuế")) == [("0101234567", False)]


def test_each_place_gives_one_hit_in_page_order() -> None:
    text = "Số: 12/2026\nSố: 13/2026\n"
    assert _values(text, ("Số",)) == [("12/2026", False), ("13/2026", False)]


def test_label_with_nothing_after_it_and_no_next_line_gives_nothing() -> None:
    assert _values("Ngày ký:\n\n", ("Ngày ký",)) == []


def test_blank_line_after_label_is_skipped_for_the_next_value() -> None:
    assert _values("Ngày ký:\n\n   05/03/2026\n", ("Ngày ký",)) == [("05/03/2026", True)]


def test_span_offsets_point_at_the_value_in_the_page_text() -> None:
    text = "Xin chào\nNgày: 05/03/2026"
    hit = next(after_label(PageText(2, text), ("Ngày",)))
    assert text[hit.span.start : hit.span.end] == "05/03/2026"
    assert hit.span.end == len(text)
