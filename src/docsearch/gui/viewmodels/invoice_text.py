"""Text helpers of the invoices view (M13-T10): flag sentences, PDF-link words and amounts.

Pure functions over the catalog; no Qt, no I/O. A flag's sentence is looked up by its message key
plus a variant suffix (``invoice.flag.tax_code.seller``); its values fill the ``{name}`` slots.
A flag this version does not know still gets a sentence (``invoices.flag_unknown``), never a crash.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import InvoiceFlag, PdfLink
from docsearch.gui.i18n import Catalog
from docsearch.text.amounts import format_amount, parse_plain_decimal

NONE_VALUE: Final = "none"
AMOUNT_NAMES: Final = frozenset({"expected", "found"})
_VARIANT_NAMES: Final = ("party", "problem", "part")
_PDF_KEYS: Final[Mapping[str, str]] = {
    PdfLink.STEM.value: "invoices.pdf_stem",
    PdfLink.TEXT.value: "invoices.pdf_text",
    PdfLink.NONE.value: "invoices.pdf_none",
    PdfLink.SEVERAL.value: "invoices.pdf_several",
}


def _variant_suffix(names: Mapping[str, str]) -> str:
    """``.seller`` for ``party=seller``; ``.row`` for a VAT-rate row; empty for the rest."""
    for name in _VARIANT_NAMES:
        if name in names:
            return f".{names[name]}"
    if "row" in names:
        return ".row"
    return ""


def _value_text(catalog: Catalog, name: str, value: str, currency: str | None) -> str:
    """A flag value as the sentence shows it: money with separators, ``none`` translated."""
    if value == NONE_VALUE:
        return catalog.t("invoices.none")
    if name not in AMOUNT_NAMES:
        return value
    number = parse_plain_decimal(value)
    if number is None:
        return value
    if currency is None:
        return f"{number:f}"
    return format_amount(number, currency)


def flag_sentence(catalog: Catalog, flag: InvoiceFlag, *, currency: str | None = None) -> str:
    """One plain sentence for ``flag``; amounts use ``currency`` when it is known."""
    names = dict(flag.values)
    key = f"{flag.message_key}{_variant_suffix(names)}"
    params = {name: _value_text(catalog, name, value, currency) for name, value in flag.values}
    try:
        text = catalog.t(key, **params)
    except (KeyError, IndexError, ValueError):
        return catalog.t("invoices.flag_unknown", code=flag.code)
    if text == key:
        return catalog.t("invoices.flag_unknown", code=flag.code)
    return text


_ANSWER_KEYS: Final[Mapping[str, str]] = {
    "contracts.answer_no_index": "invoices.answer_no_index",
    "contracts.answer_unknown_record": "invoices.answer_unknown_record",
}


def invoice_answer_key(key: str | None) -> str | None:
    """The invoice text of a refused answer; the two that say "contract" have their own text."""
    if key is None:
        return None
    return _ANSWER_KEYS.get(key, key)


def pdf_note(catalog: Catalog, pdf_link: str) -> str:
    """Words for how an invoice found its PDF; an unknown value reads as "No PDF found"."""
    return catalog.t(_PDF_KEYS.get(pdf_link, "invoices.pdf_none"))


def amount_text(
    catalog: Catalog, value: Decimal | None, currency: str, *, none_key: str = "invoices.none"
) -> str:
    """An amount for the view: money text, or the word "none" when the document does not write it.

    ``none_key`` is the catalog key of that word; the contracts view passes its own (M15-T11).
    """
    if value is None:
        return catalog.t(none_key)
    return format_amount(value, currency)
