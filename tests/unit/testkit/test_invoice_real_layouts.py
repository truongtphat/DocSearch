"""Tests of the realistic tuning invoices (M15-T32, fix round 1).

Every draw of every realistic family must show the contents an invoice needs and no value before
its label; each look is in the number of families the brief asks for; the look-alikes carry the
signs of a real paper. The checks read the drawn draft (``invoice_real_checks``, the feature
predicates), never the PDF or the reading rules. Draws come from ``draw_document``, so a draw can
be repeated.
"""

from __future__ import annotations

import itertools
from datetime import date

import pytest

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import INVOICE_NUMBER, INVOICE_SERIAL, ISSUE_DATE, Split
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder
from docsearch_testkit.invoice_real_families import (
    REAL_INVOICES,
    REAL_LOOK_ALIKES,
    REAL_TAGS,
)
from tests.unit.testkit.invoice_feature_base import placed_texts
from tests.unit.testkit.invoice_features import CHECKS
from tests.unit.testkit.invoice_probe import draw_document
from tests.unit.testkit.invoice_real_checks import label_problems, line_problems, required_problems

DRAWS = 4
MAX_ITEMS = 12
LOOK_SIGNS: dict[str, tuple[str, ...]] = {
    "real_look_list": ("mã số thuế", "ký hiệu", "stt", "thành tiền"),
    "real_look_voucher": ("mã số thuế", "stt", "tổng tiền"),
    "real_look_minutes": ("mã số thuế", "địa chỉ"),
}


def _draw(family: InvoiceFamily, n: int) -> InvoiceDraft:
    return draw_document(family, n)


def _count(tag: str) -> int:
    return sum(tag in family.tags for family in REAL_INVOICES)


def _item_numbers(draft: InvoiceDraft) -> list[int]:
    """The item numbers of a draft: the digits written in the column of the first "1"."""
    texts = [placed for _, placed in placed_texts(draft)]
    ones = [placed for placed in texts if placed.text == "1"]
    if not ones:
        return []
    column = ones[0].x
    return [int(placed.text) for placed in texts if placed.text.isdigit() and placed.x == column]


def test_every_real_tag_is_shown_by_at_least_two_families() -> None:
    shown = [tag for family in REAL_INVOICES for tag in family.tags]
    counts = {tag: shown.count(tag) for tag in set(shown)}
    assert {tag for tag, count in counts.items() if count < 2} == set()
    assert set(shown) == {tag for tags in REAL_TAGS.values() for tag in tags.split()}


def test_real_families_have_twelve_layouts_and_three_look_alikes() -> None:
    assert len(REAL_INVOICES) == 12
    assert len(REAL_LOOK_ALIKES) == 3
    assert all(
        family.doc_type is None and family.tags == {"look_alike"} for family in REAL_LOOK_ALIKES
    )


def test_real_invoice_dates_fall_in_the_year_of_the_serial() -> None:
    for family in REAL_INVOICES:
        for n in range(DRAWS):
            fields = _draw(family, n).fields()
            days = [item.value for item in fields if item.name == ISSUE_DATE]
            for serial in (item.raw for item in fields if item.name == INVOICE_SERIAL):
                assert all(
                    isinstance(day, date) and day.year % 100 == int(serial[1:3]) for day in days
                )


@pytest.mark.parametrize("family", REAL_INVOICES, ids=lambda item: item.name)
def test_every_draw_shows_the_contents_an_invoice_needs(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        assert required_problems(_draw(family, n), family.tags) == []


@pytest.mark.parametrize("family", REAL_INVOICES, ids=lambda item: item.name)
def test_no_value_stands_before_its_label(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        assert label_problems(_draw(family, n)) == []


def test_the_label_check_finds_a_value_before_its_label() -> None:
    page = PageBuilder()
    number = FieldPiece(INVOICE_NUMBER, "00000004", "00000004")
    page.text(56.0, 100.0, "00000004 Số hóa đơn", number)
    draft = InvoiceDraft("sample", Split.TUNING, DocumentType.INVOICE, (page.build(),))
    assert label_problems(draft) == ["page 1: invoice_number stands with no label before it"]


def test_the_content_check_names_a_missing_block() -> None:
    page = PageBuilder()
    page.text(56.0, 100.0, "HÓA ĐƠN")
    draft = InvoiceDraft("sample", Split.TUNING, DocumentType.INVOICE, (page.build(),))
    problems = required_problems(draft, frozenset())
    assert "no signature block" in problems
    assert "no label of the amount in words" in problems


def test_the_table_has_a_full_grid_in_five_families_and_lines_only_in_three() -> None:
    assert _count("grid_full") >= 5
    assert _count("grid_horizontal") == 3


def test_a_frame_goes_round_two_pages() -> None:
    assert _count("frame_page") == 2


def test_the_form_of_payment_is_in_five_families() -> None:
    assert _count("payment_method") == 5


def test_the_lookup_line_is_in_three_families() -> None:
    assert _count("lookup_line") == 3


def test_a_signature_block_is_in_at_least_eight_families() -> None:
    assert _count("signature") >= 8
    assert _count("signature_valid") == 4


def test_the_rate_summary_has_a_total_column_in_two_families() -> None:
    assert _count("rate_total_column") == 2


def test_the_amount_in_words_sits_under_its_label_in_two_families() -> None:
    assert _count("words_below") == 2


def test_a_full_stop_stands_outside_the_words_in_two_families() -> None:
    assert _count("words_period") == 2


def test_the_amount_in_words_starts_with_a_capital_in_at_least_half() -> None:
    assert _count("words_capital") >= len(REAL_INVOICES) // 2


@pytest.mark.parametrize("family", REAL_INVOICES, ids=lambda item: item.name)
def test_every_declared_tag_of_a_real_family_holds_on_each_draw(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        draft = _draw(family, n)
        for tag in sorted(family.tags):
            assert CHECKS[tag](draft), f"draw {n} of {family.name} does not show {tag}"


def test_items_run_from_one_to_twelve_and_one_family_has_a_single_item() -> None:
    single = []
    for family in REAL_INVOICES:
        for n in range(DRAWS):
            numbers = _item_numbers(_draw(family, n))
            assert 1 <= len(numbers) <= MAX_ITEMS, family.name
        if len(_item_numbers(_draw(family, 0))) == 1:
            single.append(family.name)
    assert single == ["real_label_grid"]


@pytest.mark.parametrize("family", REAL_LOOK_ALIKES, ids=lambda item: item.name)
def test_a_look_alike_carries_the_signs_of_a_real_paper(family: InvoiceFamily) -> None:
    draft = _draw(family, 0)
    text = " ".join(placed.text for _, placed in placed_texts(draft)).casefold()
    for sign in LOOK_SIGNS[family.name]:
        assert sign in text, f"{family.name} has no {sign!r}"


MIN_GAP = 3.0


@pytest.mark.parametrize("family", REAL_INVOICES, ids=lambda item: item.name)
def test_texts_on_one_line_keep_a_gap(family: InvoiceFamily) -> None:
    """Two texts on one baseline never run into each other (the summary columns did once)."""
    for n in range(DRAWS):
        line: dict[tuple[int, float], list[tuple[float, float, str]]] = {}
        for page_no, placed in placed_texts(_draw(family, n)):
            key = (page_no, round(placed.baseline, 1))
            line.setdefault(key, []).append((placed.x, placed.x + placed.width, placed.text))
        for key, spans in line.items():
            spans.sort()
            for (_, left_end, left), (right_start, _, right) in itertools.pairwise(spans):
                assert right_start - left_end >= MIN_GAP, f"{family.name} {key}: {left!r} {right!r}"


@pytest.mark.parametrize("family", REAL_INVOICES, ids=lambda family: family.name)
def test_no_table_line_touches_a_text(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        assert line_problems(_draw(family, n)) == []


def test_the_line_check_finds_a_line_on_a_text() -> None:
    page = PageBuilder()
    page.text(100.0, 200.0, "350.000")
    page.vertical(100.0, 190.0, 210.0)
    draft = InvoiceDraft("sample", Split.TUNING, DocumentType.INVOICE, (page.build(),))
    assert line_problems(draft) != []
