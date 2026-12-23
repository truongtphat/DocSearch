"""The typed value of a corrected text, by the type of the field (M15-T10, D-114).

The type of the value DocSearch read decides the rule: a date, an amount, text, a currency or a
party tax code. A refused text raises :class:`FieldAnswerError` with a plain reason and an
example; the message never repeats the text typed. The tax code checksum is not checked: a
person reads it from the paper. Nothing here logs.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal

from docsearch.common.errors import FieldAnswerCode, FieldAnswerError
from docsearch.domain.document_fields import DocumentField, FieldValue
from docsearch.domain.document_lists import CURRENCY, MAX_ABS_AMOUNT, PARTY_TAX_CODE
from docsearch.text.typed_values import parse_amount, parse_date

MIN_YEAR = 1990
MAX_YEAR = 2100
MAX_TEXT_CHARS = 1000
TAX_CODE_LENGTHS = (10, 13)
_CENT = Decimal("0.01")
_SPACE_RUN = re.compile(r"\s+")
_CURRENCY = re.compile(r"[A-Za-z]{3}")
_TAX_CODE = re.compile(r"[0-9][0-9 .\-]*[0-9]")
_NOT_DIGIT = re.compile(r"[^0-9]")

EMPTY = "the value is empty"
DATE_FORM = "a date must be DD/MM/YYYY or YYYY-MM-DD, for example 04/03/2026"
YEAR_RANGE = f"the year must be from {MIN_YEAR} to {MAX_YEAR}"
AMOUNT_FORM = (
    "an amount must be a plain number such as 1250000 or 1250000.50; "
    "a separator followed by three digits counts as thousands only for VND"
)
AMOUNT_NEGATIVE = "an amount cannot be negative"
AMOUNT_TOO_LARGE = "an amount must be below 10^15"
AMOUNT_CENTS = "an amount can have at most two decimal places"
TEXT_TOO_LONG = f"the text is longer than {MAX_TEXT_CHARS} characters"
CURRENCY_FORM = "a currency is three letters, for example VND or EUR"
TAX_CODE_FORM = (
    "a tax code has 10 or 13 digits; spaces, dots or a hyphen may separate them, "
    "for example 5555555555"
)


def clean_text(text: str) -> str:
    """NFC, white space at the ends removed, each run of white space (line breaks too) one space."""
    return _SPACE_RUN.sub(" ", unicodedata.normalize("NFC", text)).strip()


def corrected_value(field: DocumentField, text: str, currency: str | None) -> FieldValue:
    """The value a person's text stands for, of the same type as the value DocSearch read.

    ``currency`` is the effective currency of the record; it decides how ``1.250`` reads.
    Raises :class:`FieldAnswerError` when the text is blank or not of the right form.
    """
    cleaned = clean_text(text)
    if not cleaned:
        raise FieldAnswerError(EMPTY, FieldAnswerCode.EMPTY)
    name = field.read.name
    if name == CURRENCY:
        return _currency(cleaned)
    if name == PARTY_TAX_CODE:
        return _tax_code(cleaned)
    value = field.read.value
    if isinstance(value, date):
        return _day(cleaned)
    if isinstance(value, Decimal):
        return _amount(cleaned, currency)
    return _text(cleaned)


def _text(cleaned: str) -> str:
    if len(cleaned) > MAX_TEXT_CHARS:
        raise FieldAnswerError(TEXT_TOO_LONG, FieldAnswerCode.TEXT_TOO_LONG)
    return cleaned


def _day(cleaned: str) -> date:
    try:
        day = parse_date(cleaned)
    except ValueError:
        raise FieldAnswerError(DATE_FORM, FieldAnswerCode.DATE_FORM) from None
    if not MIN_YEAR <= day.year <= MAX_YEAR:
        raise FieldAnswerError(YEAR_RANGE, FieldAnswerCode.YEAR_RANGE)
    return day


def _amount(cleaned: str, currency: str | None) -> Decimal:
    try:
        value = parse_amount(cleaned, currency)
    except ValueError:
        raise FieldAnswerError(AMOUNT_FORM, FieldAnswerCode.AMOUNT_FORM) from None
    return _checked_amount(value)


def _checked_amount(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise FieldAnswerError(AMOUNT_FORM, FieldAnswerCode.AMOUNT_FORM)
    if value < 0:
        raise FieldAnswerError(AMOUNT_NEGATIVE, FieldAnswerCode.AMOUNT_NEGATIVE)
    if value >= MAX_ABS_AMOUNT:
        raise FieldAnswerError(AMOUNT_TOO_LARGE, FieldAnswerCode.AMOUNT_TOO_LARGE)
    if value != value.quantize(_CENT):
        raise FieldAnswerError(AMOUNT_CENTS, FieldAnswerCode.AMOUNT_CENTS)
    return value.quantize(_CENT)


def _currency(cleaned: str) -> str:
    if _CURRENCY.fullmatch(cleaned) is None:
        raise FieldAnswerError(CURRENCY_FORM, FieldAnswerCode.CURRENCY_FORM)
    return cleaned.upper()


def _tax_code(cleaned: str) -> str:
    if _TAX_CODE.fullmatch(cleaned) is None:
        raise FieldAnswerError(TAX_CODE_FORM, FieldAnswerCode.TAX_CODE_FORM)
    digits = len(_NOT_DIGIT.sub("", cleaned))
    if digits not in TAX_CODE_LENGTHS:
        raise FieldAnswerError(TAX_CODE_FORM, FieldAnswerCode.TAX_CODE_FORM)
    return cleaned
