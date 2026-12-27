"""Tax code and document number finders (M15-T05). Check digits are built at run time."""

from __future__ import annotations

import time

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge
from docsearch.fields.finders import (
    find_amounts,
    find_dates,
    find_numbers,
    find_parties,
    find_tax_codes,
)
from docsearch.fields.finders.base import (
    CHECK_DIGIT_FAILED,
    DIGIT_REPAIRED,
    PERSONAL_ID,
    SPACING_REPAIRED,
    Found,
)
from docsearch.text.tax_code import check_digit

PREFIX = "010123456"


def _code(valid: bool, prefix: str = PREFIX) -> str:
    """A ten-digit code whose check digit passes (``valid``) or fails, built at run time."""
    expected = check_digit(prefix)
    assert expected is not None
    return prefix + str(expected if valid else (expected + 1) % 10)


def _codes(text: str) -> tuple[Found, ...]:
    items = find_tax_codes(PageText(1, text))
    for item in items:
        assert text[item.span.start : item.span.end] == item.raw
    return items


def test_valid_code_after_the_label_has_no_doubt() -> None:
    code = _code(valid=True)
    items = _codes(f"Mã số thuế: {code}\n")
    assert [(item.value, item.doubts) for item in items] == [(code, ())]


def test_failed_check_digit_gives_a_doubt() -> None:
    code = _code(valid=False)
    items = _codes(f"MST: {code}\n")
    assert [(item.value, item.doubts) for item in items] == [(code, (CHECK_DIGIT_FAILED,))]


def test_label_followed_by_a_tab_still_gives_the_code() -> None:
    code = _code(valid=True)
    items = _codes(f"Mã số thuế\t: {code}\n")
    assert [(item.value, item.doubts) for item in items] == [(code, ())]
    items = _codes(f"MST\t{code}\n")
    assert [(item.value, item.doubts) for item in items] == [(code, ())]


def test_branch_code_and_spaced_code_are_canonical_values() -> None:
    code = _code(valid=True)
    branch = _codes(f"Tax code: {code}-001\n")
    assert [item.value for item in branch] == [f"{code}-001"]
    spaced = f"{code[:3]} {code[3:6]} {code[6:]}"
    items = _codes(f"Mã số thuế: {spaced}\n")
    assert [item.value for item in items] == [code]
    assert items[0].raw == spaced


def test_personal_id_is_a_form_with_a_doubt() -> None:
    items = _codes("MST: 001234567890\n")
    assert [(item.value, item.doubts) for item in items] == [("001234567890", (PERSONAL_ID,))]


def test_one_ocr_letter_in_a_code_is_repaired_with_a_doubt() -> None:
    code = _code(valid=True)
    text = f"MST: O{code[1:]}\n"
    items = _codes(text)
    assert [(item.value, item.raw, item.doubts) for item in items] == [
        (code, f"O{code[1:]}", (DIGIT_REPAIRED,))
    ]
    assert (
        judge(items[0], source=RecordSource.TEXT, labelled=True, agrees=True)[0] is FieldLevel.CHECK
    )


@pytest.mark.parametrize(
    ("template", "value", "raw", "doubts"),
    [
        ("Mã số thuế: {code}\n123 Đường Mẫu", "{code}", "{code}", ()),
        ("MST: {code}\n12 Đường Mẫu", "{code}", "{code}", ()),
        ("MST: {code}\n1234 Đường Mẫu", "{code}", "{code}", ()),
        ("MST: {code}-001\n12 Đường Mẫu", "{code}-001", "{code}-001", ()),
        ("MST: {head}\n{mid} {tail} x", "{code}", "{head}\n{mid} {tail}", (SPACING_REPAIRED,)),
    ],
)
def test_complete_code_is_not_joined_with_the_next_line(
    template: str, value: str, raw: str, doubts: tuple[str, ...]
) -> None:
    code = _code(valid=True)
    fill = {"code": code, "head": code[:4], "mid": code[4:7], "tail": code[7:]}
    items = _codes(template.format(**fill))
    assert [(item.value, item.raw, item.doubts) for item in items] == [
        (value.format(**fill), raw.format(**fill), doubts)
    ]


def test_code_without_a_label_or_with_a_bad_form_gives_nothing() -> None:
    assert _codes(f"Số {_code(valid=True)}\n") == ()
    assert _codes("MST: 12345\n") == ()


def test_document_number_is_kept_as_written_and_cut_at_a_comma() -> None:
    text = "Số: 12/2026/HĐMB-ABC, ngày 05 tháng 3 năm 2026"
    items = find_numbers(PageText(1, text), ("Số",))
    assert [item.value for item in items] == ["12/2026/HĐMB-ABC"]
    assert text[items[0].span.start : items[0].span.end] == items[0].raw


def test_document_number_ends_at_two_spaces_or_the_word_ngay() -> None:
    text = "Số hợp đồng: 15/2026/HĐMB-SM  Bên mua\nHợp đồng số 9/2026 ngày 01/02/2026"
    values = [
        item.value for item in find_numbers(PageText(1, text), ("Số hợp đồng", "Hợp đồng số"))
    ]
    assert values == ["15/2026/HĐMB-SM", "9/2026"]


def test_document_number_must_hold_a_digit() -> None:
    assert find_numbers(PageText(1, "Số: ABC\n"), ("Số",)) == ()


def test_time_grows_no_faster_than_the_line() -> None:
    """Eight times the text may take about eight times as long, never sixty-four."""

    def seconds(size: int) -> float:
        texts = ("mã số thuế 01 ", "lo5bSo|", "1.250.000 ", "1 ")
        pages = [PageText(1, (unit * size)[: size * 2]) for unit in texts]
        started = time.perf_counter()
        for page in pages:
            find_dates(page)
            find_tax_codes(page)
            find_amounts(page)
            find_parties(page)
        return time.perf_counter() - started

    small = min(seconds(2_000) for _ in range(3))
    large = min(seconds(16_000) for _ in range(2))
    assert large < 24 * small


def test_long_lines_are_read_in_seconds() -> None:
    long = "Ngày ký: " + "ab 1 " * 4000 + "\n" + "Mã số thuế " + "1 " * 10000 + "\n"
    page = PageText(1, long)
    started = time.perf_counter()
    find_dates(page)
    find_tax_codes(page)
    find_numbers(page, ("Ngày ký",))
    find_amounts(page)
    find_parties(page)
    assert time.perf_counter() - started < 5.0
