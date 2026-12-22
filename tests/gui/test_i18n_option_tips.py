"""The tips of the Advanced options name the labels the user sees today, in both languages.

The option "Allow small spelling differences" was called "OCR typos" in the tips; the test checks
each tip against the catalog label of the option it speaks about (M14-T21).
"""

from __future__ import annotations

import pytest

from docsearch.gui.i18n import Catalog, load_catalog

pytestmark = pytest.mark.gui

OCR_LABEL = "advanced.ocr_typos"
ACCENTS_LABEL = "advanced.accents"
ALL_WORDS_LABEL = "advanced.match_all"
# tip key -> the catalog labels the tip must name (quoted or in words)
TIPS = {
    "advanced.tip_typos_match": (OCR_LABEL, ALL_WORDS_LABEL),
    "advanced.tip_typos_accents": (ACCENTS_LABEL, OCR_LABEL),
    "advanced.tip_accents_typos": (OCR_LABEL, ACCENTS_LABEL),
}
OLD_NAME = "ocr typos"


def _catalog(language: str) -> Catalog:
    catalog = load_catalog()
    catalog.set_language(language)
    return catalog


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize(("tip", "labels"), list(TIPS.items()))
def test_i18n_each_tip_contains_the_current_label_it_speaks_about(
    language: str, tip: str, labels: tuple[str, ...]
) -> None:
    catalog = _catalog(language)
    text = catalog.t(tip).lower()

    for label_key in labels:
        assert catalog.t(label_key).lower() in text, (tip, label_key)


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize("tip", list(TIPS))
def test_i18n_no_tip_uses_the_old_name_of_the_option(language: str, tip: str) -> None:
    assert OLD_NAME not in _catalog(language).t(tip).lower()


def test_i18n_english_tips_have_the_exact_label_text() -> None:
    catalog = _catalog("en")

    assert catalog.t("advanced.tip_typos_match") == (
        "'Allow small spelling differences' works only with 'All words'."
    )
    assert catalog.t("advanced.tip_typos_accents") == (
        "Turn off 'Accents must match' to use 'Allow small spelling differences'."
    )
    assert catalog.t("advanced.tip_accents_typos") == (
        "Turn off 'Allow small spelling differences' to use 'Accents must match'."
    )
