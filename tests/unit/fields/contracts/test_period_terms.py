"""Start and end dates on forms the testkit does not hold (M15-T47, step 4).

Usual forms give both dates as written; near misses (laws, authorisations, other contracts, other
periods of the same paper) give no date; an end before the start, or two different periods, make
the date a value to check. Fictional forms only, written for these rules.
"""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.document_lists import END_DATE, START_DATE
from tests.unit.fields.contracts.period_wordings import (
    PERIOD_NEAR_MISSES,
    PERIOD_USUAL,
)
from tests.unit.fields.contracts.support import by_name, read_fields
from tests.unit.fields.contracts.terms_support import (
    CHECK,
    SURE,
    article,
    contract_titled,
    contract_with,
    is_no_value_or_check,
)

# ---------------------------------------------------------------- step 4: start and end


@pytest.mark.parametrize(
    ("form", "line", "start", "end"), PERIOD_USUAL, ids=[item[0] for item in PERIOD_USUAL]
)
def test_usual_period_form_gives_start_and_end(
    form: str, line: str, start: date | None, end: date
) -> None:
    fields = read_fields(contract_with(*article("Điều 3. Thời hạn", *line.split("\n"))))
    start_field = by_name(fields, START_DATE)
    end_field = by_name(fields, END_DATE)
    assert start_field is not None and start is not None, form
    assert (start_field.value, start_field.level) == (start, SURE), form
    assert end_field is not None, form
    assert (end_field.value, end_field.level) == (end, SURE), form


@pytest.mark.parametrize(
    ("form", "line"), PERIOD_NEAR_MISSES, ids=[item[0] for item in PERIOD_NEAR_MISSES]
)
def test_near_miss_gives_no_period_date(form: str, line: str) -> None:
    fields = read_fields(contract_with(*article("Điều 3. Thời hạn", line)))
    for name in (START_DATE, END_DATE):
        field = by_name(fields, name)
        assert is_no_value_or_check(field), (form, name)


def test_licence_date_after_the_contract_dates_is_not_taken() -> None:
    fields = read_fields(
        contract_with(
            *article(
                "Điều 3. Thời hạn",
                "Thời hạn hợp đồng: từ ngày 01/02/2026 đến ngày 31/01/2027. "
                "Giấy phép hành nghề số 77/GP-HN cấp từ ngày 02/02/2024.",
            )
        )
    )
    start_field = by_name(fields, START_DATE)
    end_field = by_name(fields, END_DATE)
    assert start_field is not None and end_field is not None
    assert (start_field.value, start_field.level) == (date(2026, 2, 1), SURE)
    assert (end_field.value, end_field.level) == (date(2027, 1, 31), SURE)


def test_end_before_start_makes_the_end_date_check() -> None:
    fields = read_fields(
        contract_with(
            *article("Điều 3. Thời hạn", "Thời hạn: từ ngày 31/12/2026 đến ngày 01/01/2026.")
        )
    )
    end_field = by_name(fields, END_DATE)
    assert end_field is not None
    assert end_field.level is CHECK


def test_two_different_start_dates_make_the_start_date_check() -> None:
    fields = read_fields(
        contract_with(
            *article(
                "Điều 3. Thời hạn",
                "Thời hạn: từ ngày 01/01/2026 đến ngày 31/12/2026.",
                "Thời hạn hiệu lực: từ ngày 01/02/2026 đến ngày 31/12/2026.",
            )
        )
    )
    start_field = by_name(fields, START_DATE)
    assert start_field is not None
    assert start_field.level is CHECK


def test_freight_dates_are_sure_when_the_title_names_freight() -> None:
    fields = [
        by_name(
            read_fields(
                contract_titled(
                    "HỢP ĐỒNG VẬN CHUYỂN",
                    *article(
                        "Điều 3. Thời hạn",
                        "Ngày bắt đầu vận chuyển: 04/06/2026.",
                        "Ngày kết thúc vận chuyển: 03/06/2027.",
                    ),
                )
            ),
            name,
        )
        for name in (START_DATE, END_DATE)
    ]
    start_field, end_field = fields
    assert start_field is not None and end_field is not None
    assert (start_field.value, start_field.level) == (date(2026, 6, 4), SURE)
    assert (end_field.value, end_field.level) == (date(2027, 6, 3), SURE)


@pytest.mark.parametrize(
    ("title", "line", "start", "end"),
    [
        (
            "HỢP ĐỒNG VAY",
            "Kỳ hạn vay: từ ngày 10/05/2026 đến ngày 10/05/2028.",
            date(2026, 5, 10),
            date(2028, 5, 10),
        ),
        (
            "HỢP ĐỒNG THỬ VIỆC",
            "Thời gian thử việc: từ ngày 01/08/2026 đến ngày 30/08/2026.",
            date(2026, 8, 1),
            date(2026, 8, 30),
        ),
        (
            "PHỤ LỤC HỢP ĐỒNG",
            "Phụ lục có hiệu lực từ ngày 01/03/2026 đến ngày 28/02/2027.",
            date(2026, 3, 1),
            date(2027, 2, 28),
        ),
    ],
    ids=["loan", "probation", "appendix"],
)
def test_object_period_is_sure_when_the_subject_names_the_same_object(
    title: str, line: str, start: date, end: date
) -> None:
    text = contract_titled(title, *article("Điều 3. Thời hạn", line))
    fields = read_fields(text)
    start_field = by_name(fields, START_DATE)
    end_field = by_name(fields, END_DATE)
    assert start_field is not None and end_field is not None
    assert (start_field.value, start_field.level) == (start, SURE)
    assert (end_field.value, end_field.level) == (end, SURE)


def test_probation_period_of_an_employment_contract_is_not_the_contract_period() -> None:
    text = contract_titled(
        "HỢP ĐỒNG LAO ĐỘNG",
        *article(
            "Điều 3. Thời hạn",
            "Thời gian thử việc: từ ngày 01/08/2026 đến ngày 30/08/2026.",
        ),
    )
    fields = read_fields(text)
    assert is_no_value_or_check(by_name(fields, START_DATE))
    assert is_no_value_or_check(by_name(fields, END_DATE))


def test_appendix_period_in_a_main_contract_is_to_check_and_in_an_appendix_is_sure() -> None:
    line = "Phụ lục có hiệu lực từ ngày 01/03/2026 đến ngày 28/02/2027."
    main = read_fields(contract_titled("HỢP ĐỒNG MUA BÁN", *article("Điều 3. Thời hạn", line)))
    appendix = read_fields(contract_titled("PHỤ LỤC HỢP ĐỒNG", *article("Điều 1. Thời hạn", line)))
    main_start = by_name(main, START_DATE)
    appendix_start = by_name(appendix, START_DATE)
    assert main_start is not None and main_start.level is CHECK
    assert appendix_start is not None and appendix_start.level is SURE


@pytest.mark.parametrize(
    "title", ["HỢP ĐỒNG MUA BÁN HÀNG HÓA", "HỢP ĐỒNG THUÊ KHO BÃI", "HỢP ĐỒNG VAY VỐN"]
)
def test_appendix_period_in_a_main_contract_of_any_kind_is_to_check(title: str) -> None:
    line = "Phụ lục có hiệu lực từ ngày 01/03/2026 đến ngày 28/02/2027."
    fields = read_fields(contract_titled(title, *article("Điều 3. Thời hạn", line)))
    start = by_name(fields, START_DATE)
    assert start is not None and start.level is CHECK


@pytest.mark.parametrize(
    "line",
    [
        "Thời hạn thuê: từ ngày 01/02/2026 đến ngày 01/02/2027.",
        "Thời hạn vay: từ ngày 01/08/2026 đến ngày 31/07/2027.",
        "Thời gian thử việc: từ ngày 01/08/2026 đến ngày 30/08/2026.",
        "Thời gian thi công: từ ngày 01/09/2026 đến ngày 30/11/2026.",
        "Thời gian làm việc: từ ngày 01/02/2026 đến ngày 05/02/2026.",
    ],
)
def test_object_period_of_a_sale_contract_has_both_dates_to_check(line: str) -> None:
    fields = read_fields(
        contract_titled("HỢP ĐỒNG MUA BÁN HÀNG HÓA", *article("Điều 3. Thời hạn", line))
    )
    start = by_name(fields, START_DATE)
    end = by_name(fields, END_DATE)
    assert start is not None and start.level is CHECK
    assert end is not None and end.level is CHECK
