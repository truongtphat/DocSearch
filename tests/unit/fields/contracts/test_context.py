"""Context of the contract reader (M15-T08): finds computed once, lines, articles and words."""

from __future__ import annotations

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.contracts.context import build_context, has_word, line_at
from tests.unit.fields.contracts.support import doc, sale_text


def test_context_has_one_entry_per_page_with_source_and_numbers() -> None:
    ctx = build_context(doc(sale_text(), "Điều 9. Khác\nNội dung."))
    assert ctx.source is RecordSource.TEXT
    assert [pf.page.number for pf in ctx.pages] == [1, 2]
    assert ctx.first() is ctx.pages[0]


def test_empty_document_has_no_first_page() -> None:
    assert build_context(doc()).first() is None


def test_first_article_offset_is_the_heading_line_start() -> None:
    text = "HỢP ĐỒNG DEMO\nĐiều 1. Đối tượng\nNội dung."
    pf = build_context(doc(text)).pages[0]
    assert pf.first_article == text.index("Điều 1.")


def test_no_article_gives_no_first_article_offset() -> None:
    pf = build_context(doc("HỢP ĐỒNG DEMO\nNội dung.")).pages[0]
    assert pf.first_article is None


def test_line_at_finds_the_line_holding_an_offset() -> None:
    text = "Dòng một\nDòng hai"
    lines = build_context(doc(text)).pages[0].lines
    found = line_at(lines, text.index("hai"))
    assert found is not None
    assert found.text == "Dòng hai"
    assert line_at(lines, len(text) + 5) is None


def test_has_word_matches_whole_words_with_or_without_accents() -> None:
    assert has_word("thanh pho vi du, ngay 5 thang 3", ("thành phố",))
    assert has_word("ky ket ngay 5", ("ký kết",))
    assert not has_word("ngay sinh", ("sinh viên",))
    assert not has_word("giao hang", ("giay",))
