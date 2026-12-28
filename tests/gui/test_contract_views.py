"""The contract view values (M15-T11): list rows, totals, fields and their states, and the texts.

The English and Vietnamese catalogs are the real files. Every key the contracts screen can show
(each field name, state, reason the reader can emit, answer code and message) must have a text in
both languages; the test goes through all of them. Values are fictional.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from docsearch.common.errors import FieldAnswerCode
from docsearch.domain.document_fields import (
    DocumentField,
    FieldAnswer,
    FieldState,
    RecordSource,
)
from docsearch.domain.document_lists import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    END_DATE,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    DocumentTotals,
)
from docsearch.fields.certainty import (
    CHECK_FAILED,
    COMPETING_VALUES,
    CROSS_CHECKED,
    LABELLED,
    NO_LABEL,
    UNCONFIRMED_SCAN,
)
from docsearch.fields.contracts.heading import OCR_LETTER, TRAILING_TEXT
from docsearch.fields.contracts.parties import MANY_PARTIES, NEXT_PAGE
from docsearch.fields.contracts.payment import LONG_PASSAGE, OPEN_PASSAGE
from docsearch.fields.finders.base import (
    AMBIGUOUS_DATE,
    AMBIGUOUS_SEPARATOR,
    CHECK_DIGIT_FAILED,
    DIGIT_REPAIRED,
    LAYOUT_NAME,
    NO_CURRENCY,
    NO_ROLE,
    PERSONAL_ID,
    ROLE_JOINED,
    SPACING_REPAIRED,
)
from docsearch.gui.i18n import discover_languages
from docsearch.gui.viewmodels.contract_answers import ANSWER_FAILED, answer_key
from docsearch.gui.viewmodels.contract_filters import ERROR_AMOUNT, ERROR_DATE, ERROR_RANGE
from docsearch.gui.viewmodels.contract_views import (
    detail_view,
    field_view,
    row_of,
    totals_row,
)
from docsearch.gui.viewmodels.contracts_vm import (
    ERROR_GONE,
    ERROR_READ,
    NOTICE_ANSWERED,
    NOTICE_EXPORTED,
)
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import english_catalog
from tests.gui.test_contracts_vm import PARTIES, _read, detail_of, path_of

ANSWERED_AT = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
READER_FIELD_NAMES = (
    TITLE,
    CONTRACT_NUMBER,
    APPENDIX_OF,
    SIGNING_DATE,
    START_DATE,
    END_DATE,
    DURATION,
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_ROLE,
    PARTY_NAME,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
)
READER_REASONS = (
    NO_LABEL,
    COMPETING_VALUES,
    CHECK_FAILED,
    UNCONFIRMED_SCAN,
    LABELLED,
    CROSS_CHECKED,
    TRAILING_TEXT,
    OCR_LETTER,
    MANY_PARTIES,
    NEXT_PAGE,
    LONG_PASSAGE,
    OPEN_PASSAGE,
    AMBIGUOUS_DATE,
    AMBIGUOUS_SEPARATOR,
    DIGIT_REPAIRED,
    SPACING_REPAIRED,
    CHECK_DIGIT_FAILED,
    PERSONAL_ID,
    NO_CURRENCY,
    LAYOUT_NAME,
    NO_ROLE,
    ROLE_JOINED,
)
STATES = ("sure", "check", "confirmed", "corrected", "rejected")
SOURCES = ("text", "scan", "word")
ERROR_KEYS = (
    ERROR_AMOUNT,
    ERROR_DATE,
    ERROR_RANGE,
    ERROR_READ,
    ERROR_GONE,
    NOTICE_EXPORTED,
    NOTICE_ANSWERED,
    ANSWER_FAILED,
    "error.moved",
    "error.action",
    "error.export",
    "error.export_exists",
    "error.export_empty",
)


def _text_field(name: str, value: str, *, index: int = 0) -> DocumentField:
    """A field read as sure from the text, with no answer."""
    return DocumentField(_read(name, value, index=index))


def _answered(field: DocumentField, answer: FieldAnswer) -> DocumentField:
    return DocumentField(field.read, answer)


def _field_of(name: str, *, index: int = 0) -> DocumentField:
    detail = detail_of(1, checks=1)
    found = detail.stored.record.get(name, index)
    assert found is not None
    return found


# List rows and totals


def test_a_row_shows_its_values_as_text() -> None:
    detail = detail_of(4, copies=(9,))
    row = row_of(detail.row, english_catalog())
    assert row.number_text == "HD-4"
    assert row.date_text == "2026-03-04"
    assert row.end_date_text == "2027-03-04"
    assert row.parties == PARTIES
    assert row.value_text == format_amount(Decimal("1000000.00"), "VND")
    assert (row.copies, row.to_check, row.value_settled) == (1, 0, True)


def test_a_missing_number_date_or_value_shows_the_none_word() -> None:
    detail = detail_of(5, value=None, currency=None)
    row = row_of(detail.row, english_catalog())
    assert row.value_text == "none"
    assert row.currency is None


def test_a_value_without_currency_is_plain_digits() -> None:
    detail = detail_of(6, currency=None)
    row = row_of(detail.row, english_catalog())
    assert row.value_text == "1000000.00"


def test_totals_show_the_settled_total_per_currency() -> None:
    line = totals_row(
        DocumentTotals(currency="VND", count=2, total=Decimal("3000000"), to_check=1, copies=1)
    )
    assert line.total_text == format_amount(Decimal("3000000"), "VND")
    assert (line.count, line.to_check, line.copies) == (2, 1, 1)


# Fields and their states


def test_a_sure_read_value_has_the_sure_state_and_can_be_confirmed_rejected_only() -> None:
    view = field_view(_field_of("contract_number"), "VND", english_catalog())
    assert view.key == ("contract_number", 0)
    assert view.state_key == "contracts.state_sure"
    assert view.value == "HD-1"
    assert view.read_value is None
    assert (view.can_confirm, view.can_reject, view.can_undo) == (True, True, False)


def test_a_value_to_check_has_the_check_state_and_its_reasons() -> None:
    view = field_view(_field_of("contract_value"), "VND", english_catalog())
    assert view.state_key == "contracts.state_check"
    assert view.reason_keys == ("contracts.reason_no_label",)
    assert view.value == format_amount(Decimal("1000000.00"), "VND")


@pytest.mark.parametrize(
    ("answer", "state_key", "can"),
    [
        (
            FieldAnswer(FieldState.CONFIRMED, ANSWERED_AT),
            "contracts.state_confirmed",
            (False, True, True),
        ),
        (
            FieldAnswer(FieldState.REJECTED, ANSWERED_AT),
            "contracts.state_rejected",
            (True, False, True),
        ),
    ],
)
def test_an_answered_field_says_its_state_and_what_may_follow(
    answer: FieldAnswer, state_key: str, can: tuple[bool, bool, bool]
) -> None:
    field = _answered(_field_of("contract_value"), answer)
    view = field_view(field, "VND", english_catalog())
    assert view.state_key == state_key
    assert (view.can_confirm, view.can_reject, view.can_undo) == can


def test_a_correction_shows_the_value_in_use_and_the_value_as_read() -> None:
    corrected = Decimal("1500000.00")
    field = _answered(
        _field_of("contract_value"),
        FieldAnswer(FieldState.CORRECTED, ANSWERED_AT, corrected),
    )
    view = field_view(field, "VND", english_catalog())
    assert view.state_key == "contracts.state_corrected"
    assert view.value == format_amount(corrected, "VND")
    assert view.read_value == format_amount(Decimal("1000000.00"), "VND")
    assert (view.can_confirm, view.can_reject, view.can_undo) == (True, True, True)


def test_a_rejected_field_shows_no_value_in_use_and_the_value_as_read() -> None:
    field = _answered(_field_of("contract_value"), FieldAnswer(FieldState.REJECTED, ANSWERED_AT))
    view = field_view(field, "VND", english_catalog())
    assert view.value == "none"
    assert view.read_value == format_amount(Decimal("1000000.00"), "VND")


def test_a_party_field_carries_its_party_number_and_passage_and_page() -> None:
    field = _text_field("party_name", "Beta Co", index=1)
    view = field_view(field, None, english_catalog())
    assert view.party == 2
    assert view.label_key == "contracts.field_party_name"
    assert view.as_written == "Beta Co"
    assert view.page == 1


def test_a_single_field_has_no_party_number() -> None:
    view = field_view(_text_field("title", "Sale"), None, english_catalog())
    assert view.party is None


# The detail


def test_the_detail_lists_the_fields_in_the_record_order() -> None:
    detail = detail_of(2, copies=(3, 4))
    view = detail_view(detail, english_catalog())
    assert [field.key for field in view.fields] == [
        field.read.key for field in detail.stored.record.fields
    ]
    assert view.copies == (str(path_of(3)), str(path_of(4)))
    assert view.file_name == "contract-2.docx"


def test_the_source_of_the_text_is_a_catalog_key() -> None:
    detail = detail_of(2)
    for source, key in [
        (RecordSource.TEXT, "contracts.source_text"),
        (RecordSource.SCAN, "contracts.source_scan"),
        (RecordSource.WORD, "contracts.source_word"),
    ]:
        record = replace(detail.stored.record, source=source)
        moved = replace(detail, stored=replace(detail.stored, record=record))
        assert detail_view(moved, english_catalog()).source_key == key


# Texts: every key the screen can show exists in both languages


def _keys_the_screen_can_show() -> set[str]:
    keys = {f"contracts.field_{name}" for name in READER_FIELD_NAMES}
    keys |= {f"contracts.state_{state}" for state in STATES}
    keys |= {f"contracts.reason_{code}" for code in READER_REASONS}
    keys |= {f"contracts.source_{source}" for source in SOURCES}
    keys |= {answer_key(code) for code in FieldAnswerCode}
    keys |= {"contracts.none", "contracts.title", *ERROR_KEYS}
    keys |= {f"contracts.{name}" for name in _filter_label_names()}
    return keys


def _filter_label_names() -> tuple[str, ...]:
    return (
        "label_party",
        "label_tax_code",
        "label_value_min",
        "label_value_max",
        "label_date_from",
        "label_date_to",
        "label_end_from",
        "label_end_to",
        "label_currency",
        "label_needs_checking",
        "label_sort",
        "sort_date_desc",
        "sort_date_asc",
        "sort_value_desc",
        "sort_value_asc",
        "sort_end_asc",
    )


def test_every_key_the_screen_can_show_has_a_text_in_both_languages() -> None:
    languages = discover_languages()
    assert set(languages) >= {"en", "vi"}
    missing = [
        (code, key)
        for key in sorted(_keys_the_screen_can_show())
        for code in ("en", "vi")
        if not languages[code].get(key)
    ]
    assert missing == []


def test_every_answer_code_has_its_own_text() -> None:
    en = discover_languages()["en"]
    texts = [en[answer_key(code)] for code in FieldAnswerCode]
    assert len(set(texts)) == len(texts)
