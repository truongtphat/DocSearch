"""The typed value of a corrected text (M15-T10): each type good and bad, and no echo of the text.

Names, numbers and tax codes are invented. The tax codes fail the official checksum.
"""

from __future__ import annotations

import unicodedata
from datetime import date
from decimal import Decimal

import pytest

from docsearch.common.errors import FieldAnswerCode, FieldAnswerError
from docsearch.domain.document_fields import DocumentField
from docsearch.services import field_values
from docsearch.services.field_values import clean_text, corrected_value
from tests.unit.index.field_support import amount_read, date_read, text_read

TYPED_OUT = "TYPED-OUT-VALUE"


def _text_field(name: str = "title", value: str = "Old title") -> DocumentField:
    return DocumentField(text_read(name, value))


def _date_field() -> DocumentField:
    return DocumentField(date_read("signing_date", date(2026, 3, 4)))


def _amount_field(value: str = "1250") -> DocumentField:
    return DocumentField(amount_read("contract_value", Decimal(value)))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("04/03/2026", date(2026, 3, 4)),
        ("2026-03-04", date(2026, 3, 4)),
        ("1990-01-01", date(1990, 1, 1)),
    ],
)
def test_a_date_in_either_form_is_stored_as_a_date(text: str, expected: date) -> None:
    assert corrected_value(_date_field(), text, None) == expected


@pytest.mark.parametrize(
    "text",
    ["31/02/2026", "1989-12-31", "2101-01-01", "04-03-2026", "next Monday"],
)
def test_a_bad_date_is_refused(text: str) -> None:
    _assert_refused(_date_field(), text, None)


@pytest.mark.parametrize(
    ("text", "currency", "expected"),
    [
        ("1.250", "VND", Decimal("1250.00")),
        ("1.250.000", None, Decimal("1250000.00")),
        ("12.5", "USD", Decimal("12.50")),
        ("999999999999999", "VND", Decimal("999999999999999.00")),
        ("0", "VND", Decimal("0.00")),
    ],
)
def test_a_good_amount_is_stored_with_two_decimals(
    text: str, currency: str | None, expected: Decimal
) -> None:
    value = corrected_value(_amount_field(), text, currency)
    assert value == expected
    assert isinstance(value, Decimal)


@pytest.mark.parametrize(
    ("text", "currency"),
    [
        ("1.250", None),  # ambiguous without VND
        ("1.250", "USD"),
        ("1000000000000000", "VND"),  # 10**15
        ("1,250.125", "USD"),  # three decimals
        ("-5", "VND"),  # negative
        ("   ", "VND"),  # blank
        ("twelve", "VND"),
    ],
)
def test_a_bad_amount_is_refused(text: str, currency: str | None) -> None:
    _assert_refused(_amount_field(), text, currency)


def test_text_is_nfc_with_white_space_collapsed() -> None:
    decomposed = unicodedata.normalize("NFD", "Nguyễn  Văn\n\nAn ")
    value = corrected_value(_text_field(), decomposed, None)
    assert value == unicodedata.normalize("NFC", "Nguyễn Văn An")
    assert unicodedata.is_normalized("NFC", value)


def test_text_of_1000_characters_is_kept_and_1001_is_refused() -> None:
    assert corrected_value(_text_field(), "a" * 1000, None) == "a" * 1000
    _assert_refused(_text_field(), "a" * 1001, None)


@pytest.mark.parametrize("text", ["", "   ", "\n\t "])
def test_blank_text_is_refused(text: str) -> None:
    _assert_refused(_text_field(), text, None)


def test_currency_is_three_letters_stored_upper_case() -> None:
    field = DocumentField(text_read("currency", "VND"))
    assert corrected_value(field, "usd", None) == "USD"
    _assert_refused(field, "US", None)
    _assert_refused(field, "U5D", None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1111 111 111", "1111 111 111"),
        ("1111.111.111", "1111.111.111"),
        ("1111111111111", "1111111111111"),
        (" 1111-111-111 ", "1111-111-111"),
    ],
)
def test_a_tax_code_is_kept_as_typed_after_clean_up(text: str, expected: str) -> None:
    field = DocumentField(text_read("party_tax_code", "1111111111", index=0))
    assert corrected_value(field, text, None) == expected


@pytest.mark.parametrize("text", ["111111111", "11111111111", "1111A11111", "1111111111 1111111"])
def test_a_tax_code_of_the_wrong_length_or_with_letters_is_refused(text: str) -> None:
    field = DocumentField(text_read("party_tax_code", "1111111111", index=0))
    _assert_refused(field, text, None)


def test_a_refusal_never_repeats_the_typed_text() -> None:
    typed = f"{TYPED_OUT}!"
    for field, text in [
        (_date_field(), typed),
        (_amount_field(), typed),
        (_text_field(), "a" * 1001 + TYPED_OUT),
        (DocumentField(text_read("currency", "VND")), typed),
    ]:
        with pytest.raises(FieldAnswerError) as caught:
            corrected_value(field, text, None)
        assert TYPED_OUT not in str(caught.value)


def test_clean_text_collapses_white_space_and_line_breaks() -> None:
    assert clean_text("  one\r\ntwo\tthree   four  ") == "one two three four"


def _assert_refused(field: DocumentField, text: str, currency: str | None) -> None:
    """The text is refused with a message, and the message does not repeat a non-blank text."""
    with pytest.raises(FieldAnswerError) as caught:
        corrected_value(field, text, currency)
    message = str(caught.value)
    assert message
    if text.strip():
        assert text.strip() not in message


@pytest.mark.parametrize(
    ("field", "text", "currency", "code"),
    [
        (_text_field(), "   ", None, FieldAnswerCode.EMPTY),
        (_text_field(), "a" * 1001, None, FieldAnswerCode.TEXT_TOO_LONG),
        (_date_field(), "soon", None, FieldAnswerCode.DATE_FORM),
        (_date_field(), "04/03/1980", None, FieldAnswerCode.YEAR_RANGE),
        (_amount_field(), "abc", "USD", FieldAnswerCode.AMOUNT_FORM),
        (_amount_field(), "-5", "USD", FieldAnswerCode.AMOUNT_NEGATIVE),
        (_amount_field(), "1000000000000000", "USD", FieldAnswerCode.AMOUNT_TOO_LARGE),
        (DocumentField(text_read("currency", "VND")), "VNDD", None, FieldAnswerCode.CURRENCY_FORM),
        (
            DocumentField(text_read("party_tax_code", "5555555555")),
            "12",
            None,
            FieldAnswerCode.TAX_CODE_FORM,
        ),
    ],
)
def test_each_refused_value_carries_its_code(
    field: DocumentField, text: str, currency: str | None, code: FieldAnswerCode
) -> None:
    with pytest.raises(FieldAnswerError) as caught:
        corrected_value(field, text, currency)
    assert caught.value.code is code


def test_an_amount_with_three_decimals_is_refused_as_cents(monkeypatch: pytest.MonkeyPatch) -> None:
    """The parser refuses such text first; this check holds if the parser ever lets one through."""
    monkeypatch.setattr(field_values, "parse_amount", lambda text, currency: Decimal("12.345"))
    with pytest.raises(FieldAnswerError) as caught:
        corrected_value(_amount_field(), "12.345", "USD")
    assert caught.value.code is FieldAnswerCode.AMOUNT_CENTS


def test_an_accepted_value_raises_nothing() -> None:
    assert corrected_value(_amount_field(), "1250000", "VND") == Decimal("1250000.00")
