"""Text helpers of the invoices view (M13-T10): money text, flag sentences, PDF-link words."""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.invoice import InvoiceFlag, PdfLink
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.invoice_text import flag_sentence, pdf_note
from docsearch.text.amounts import format_amount, parse_plain_decimal
from tests.gui.search_fakes import english_catalog

_FLAG_SAMPLES: tuple[InvoiceFlag, ...] = (
    InvoiceFlag("tax_code", "invoice.flag.tax_code", (("party", "seller"),)),
    InvoiceFlag("tax_code", "invoice.flag.tax_code", (("party", "buyer"),)),
    InvoiceFlag("total", "invoice.flag.total", (("expected", "1000"), ("found", "900"))),
    InvoiceFlag(
        "line_amount",
        "invoice.flag.line_amount",
        (("line", "2"), ("expected", "100"), ("found", "90")),
    ),
    InvoiceFlag(
        "rate_sum",
        "invoice.flag.rate_sum",
        (("row", "1"), ("part", "base"), ("expected", "100"), ("found", "90")),
    ),
    InvoiceFlag(
        "rate_sum",
        "invoice.flag.rate_sum",
        (("row", "1"), ("part", "vat"), ("expected", "10"), ("found", "none")),
    ),
    InvoiceFlag("rate_sum", "invoice.flag.rate_sum", (("line", "3"), ("part", "summary"))),
    InvoiceFlag("vat_rate", "invoice.flag.vat_rate", (("line", "2"), ("count", "2"))),
    InvoiceFlag("vat_rate", "invoice.flag.vat_rate", (("row", "1"), ("count", "3"))),
    InvoiceFlag("currency", "invoice.flag.currency", (("currency", "XYZ"),)),
    InvoiceFlag("date", "invoice.flag.date", (("problem", "future"),)),
    InvoiceFlag("date", "invoice.flag.date", (("problem", "too_old"),)),
    InvoiceFlag("date", "invoice.flag.date", (("problem", "signed_before_issue"),)),
    InvoiceFlag("words", "invoice.flag.words", (("expected", "100000"), ("found", "none"))),
)


def _vietnamese() -> Catalog:
    return load_catalog()


@pytest.mark.parametrize(
    ("value", "currency", "expected"),
    [
        (Decimal("1234567"), "VND", "1.234.567"),
        (Decimal("1234.5"), "VND", "1.235"),
        (Decimal("1234.5"), "USD", "1.234,50"),
        (Decimal("-1000.05"), "USD", "-1.000,05"),
        (Decimal("0"), "VND", "0"),
        (Decimal("12345678901234.5"), "EUR", "12.345.678.901.234,50"),
    ],
)
def test_format_amount_uses_separators_and_currency_digits(
    value: Decimal, currency: str, expected: str
) -> None:
    assert format_amount(value, currency) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1000", Decimal("1000")),
        ("1000.50", Decimal("1000.50")),
        ("-5", Decimal("-5")),
        ("1e3", None),
        ("1,000", None),
        ("abc", None),
        ("", None),
        (" 1", None),
    ],
)
def test_parse_plain_decimal_accepts_only_plain_numbers(
    text: str, expected: Decimal | None
) -> None:
    assert parse_plain_decimal(text) == expected


@pytest.mark.parametrize("code", ["en", "vi"])
@pytest.mark.parametrize(
    "flag", _FLAG_SAMPLES, ids=lambda flag: f"{flag.message_key}-{flag.values}"
)
def test_every_flag_variant_has_a_plain_sentence(code: str, flag: InvoiceFlag) -> None:
    catalog = english_catalog() if code == "en" else _vietnamese()
    sentence = flag_sentence(catalog, flag, currency="VND")

    assert sentence.strip()
    assert "{" not in sentence and "}" not in sentence
    assert "invoice.flag" not in sentence


def test_amounts_in_a_sentence_follow_the_currency() -> None:
    flag = _FLAG_SAMPLES[2]
    assert flag_sentence(english_catalog(), flag, currency="VND") == (
        "The total is 900, but the lines add up to 1.000."
    )
    assert flag_sentence(english_catalog(), flag, currency="USD") == (
        "The total is 900,00, but the lines add up to 1.000,00."
    )


def test_none_value_reads_as_a_word() -> None:
    sentence = flag_sentence(english_catalog(), _FLAG_SAMPLES[5], currency="VND")
    assert "none" in sentence
    assert "{" not in sentence


def test_vat_rate_variants_name_line_or_row() -> None:
    catalog = english_catalog()
    assert flag_sentence(catalog, _FLAG_SAMPLES[7]) == (
        "The VAT rate on line 2 is not a valid rate. The same rate is written in 2 places."
    )
    assert "tax summary row 1" in flag_sentence(catalog, _FLAG_SAMPLES[8])


def test_summary_rate_sum_names_the_line() -> None:
    assert flag_sentence(english_catalog(), _FLAG_SAMPLES[6]) == (
        "The VAT rate on line 3 is missing from the tax summary."
    )


def test_missing_placeholder_falls_back_without_crashing() -> None:
    flag = InvoiceFlag("total", "invoice.flag.total", (("expected", "1"),))
    sentence = flag_sentence(english_catalog(), flag)
    assert sentence == "This check failed and has no plain explanation yet (total)."


def test_unknown_flag_falls_back_with_its_code() -> None:
    flag = InvoiceFlag("future_check", "invoice.flag.future_check", (("x", "1"),))
    sentence = flag_sentence(english_catalog(), flag)
    assert sentence == "This check failed and has no plain explanation yet (future_check)."
    assert "invoice.flag" not in flag_sentence(_vietnamese(), flag)


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        (PdfLink.STEM.value, "Linked by file name"),
        (PdfLink.TEXT.value, "Linked by invoice number in the PDF"),
        (PdfLink.NONE.value, "No PDF found"),
        (PdfLink.SEVERAL.value, "Several PDFs match; none linked"),
        ("unknown", "No PDF found"),
    ],
)
def test_pdf_link_words(link: str, expected: str) -> None:
    assert pdf_note(english_catalog(), link) == expected
