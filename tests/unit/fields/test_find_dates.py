"""Date finder: each written form reads back exactly; doubts and near misses (M15-T05)."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge
from docsearch.fields.finders import find_dates
from docsearch.fields.finders.base import AMBIGUOUS_DATE, DIGIT_REPAIRED, Found


def _one(text: str) -> Found:
    found = find_dates(PageText(1, text))
    assert len(found) == 1, [item.raw for item in found]
    return found[0]


def _assert_raw_is_span(text: str, items: tuple[Found, ...]) -> None:
    for item in items:
        assert text[item.span.start : item.span.end] == item.raw


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Thành phố Ví Dụ, ngày 05 tháng 3 năm 2026.", date(2026, 3, 5)),
        ("ngay 05 thang 3 nam 2026", date(2026, 3, 5)),
        ("ngày 05\ntháng 3 năm 2026", date(2026, 3, 5)),
        ("ngày ..... 05 tháng ..... 3 năm 2026", date(2026, 3, 5)),
        ("ngày 05/03/2026", date(2026, 3, 5)),
        ("Ký ngày 05-03-2026", date(2026, 3, 5)),
        ("05.03.2026", date(2026, 3, 5)),
        ("2026-03-05", date(2026, 3, 5)),
        ("Signed on 5 March 2026", date(2026, 3, 5)),
        ("March 5, 2026", date(2026, 3, 5)),
    ],
)
def test_each_form_reads_the_date(text: str, expected: date) -> None:
    item = _one(text)
    assert item.value == expected
    assert item.doubts == ()
    _assert_raw_is_span(text, (item,))


def test_slashed_date_is_day_first_and_no_doubt_on_a_vietnamese_page() -> None:
    item = _one("Hiệu lực từ 03/05/2026.")
    assert item.value == date(2026, 5, 3)
    assert item.doubts == ()


def test_both_readings_valid_on_an_english_page_give_ambiguous_date() -> None:
    item = _one("This Contract is dated 03/05/2026 between the parties.")
    assert item.value == date(2026, 5, 3)
    assert item.doubts == (AMBIGUOUS_DATE,)


def test_only_one_reading_valid_is_not_ambiguous() -> None:
    item = _one("Contract date: 25/03/2026")
    assert item.value == date(2026, 3, 25)
    assert item.doubts == ()


def test_impossible_or_out_of_range_dates_give_nothing() -> None:
    for text in ("31/02/2026", "03/25/2026", "01/01/1989", "01/01/2101", "2026-13-01"):
        assert find_dates(PageText(1, text)) == (), text


def test_blanks_in_a_form_give_nothing() -> None:
    for text in ("ngày … tháng … năm 2026", "ngày ........ tháng ........ năm 2026"):
        assert find_dates(PageText(1, text)) == (), text


def test_one_ocr_letter_is_repaired_with_a_doubt_and_raw_is_kept() -> None:
    text = "Ngày 05/03/2O26"
    item = _one(text)
    assert item.value == date(2026, 3, 5)
    assert item.raw == "05/03/2O26"
    assert item.doubts == (DIGIT_REPAIRED,)
    _assert_raw_is_span(text, (item,))
    assert judge(item, source=RecordSource.TEXT, labelled=True, agrees=True)[0] is FieldLevel.CHECK


def test_two_ocr_letters_give_nothing() -> None:
    assert find_dates(PageText(1, "O5/03/2O26")) == ()


def test_edge_years_are_read() -> None:
    assert _one("01/01/1990").value == date(1990, 1, 1)
    assert _one("31/12/2100").value == date(2100, 12, 31)


def _written(value: date, form: int) -> str:
    """One date written in one of the forms of the finder."""
    if form == 0:
        return f"ngày {value.day:02d} tháng {value.month} năm {value.year}"
    if form == 1:
        return f"{value.day:02d}/{value.month:02d}/{value.year}"
    if form == 2:
        return f"{value.day:02d}-{value.month:02d}-{value.year}"
    if form == 3:
        return f"{value.year}-{value.month:02d}-{value.day:02d}"
    return f"{value.day} {value:%B} {value.year}"


def test_five_hundred_random_dates_read_back_in_every_form() -> None:
    rng = random.Random(15_005)
    start = date(1990, 1, 1)
    for _ in range(500):
        value = start + timedelta(days=rng.randint(0, (date(2100, 12, 31) - start).days))
        form = rng.randint(0, 4)
        text = _written(value, form)
        found = find_dates(PageText(1, text))
        assert [item.value for item in found] == [value], text
        assert found[0].doubts == (), text
        _assert_raw_is_span(text, found)


@pytest.mark.parametrize(
    "text",
    ["1 5/03/2026", "15/5/03/2026", "7-15/03/2026", "05/03/2026 2"],
)
def test_digits_before_or_after_the_date_give_nothing(text: str) -> None:
    assert find_dates(PageText(1, text)) == ()


@pytest.mark.parametrize(
    ("text", "value"),
    [("ngày 15/03/2026", date(2026, 3, 15)), ("đến 14/03/2027", date(2027, 3, 14))],
)
def test_a_date_after_a_word_is_still_read(text: str, value: date) -> None:
    assert [item.value for item in find_dates(PageText(1, text))] == [value]


def test_a_document_number_before_ngay_does_not_hide_the_date() -> None:
    page = PageText(1, "Nghị định số 45 ngày 12 tháng 3 năm 2020; hợp đồng 7 ngày 05/03/2026")
    assert [item.value for item in find_dates(page)] == [date(2020, 3, 12), date(2026, 3, 5)]
