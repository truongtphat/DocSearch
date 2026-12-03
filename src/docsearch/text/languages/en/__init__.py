"""English language pack: Tesseract code eng, no fold map and no legacy encodings.

Finance rules: `.` decimal, `,` thousands, US month-first dates (D-024).
"""

from __future__ import annotations

from types import MappingProxyType

from docsearch.text.languages.base import DateOrder, FinanceRules, StaticLanguagePack

PACK = StaticLanguagePack(
    code="en",
    tesseract_code="eng",
    fold_map=MappingProxyType({}),
    finance=FinanceRules(
        decimal_sep=".",
        thousands_sep=",",
        date_order=DateOrder.MDY,
        currency_words=("USD", "EUR", "GBP"),
        code_labels=(
            "Tax ID",
            "Tax code",
            "VAT No",
            "Invoice No",
            "Invoice number",
            "Contract No",
            "Contract number",
        ),
    ),
    legacy_converters=(),
)
