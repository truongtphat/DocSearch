"""The four wider tuning families of the invoice set (M15-T13, fix round 3).

Each label group of the new families must print at least three forms that no older tuning family
prints, so the reader is measured on wordings it was not tuned to. The title, table heading and
address forms that the plan asks for must be present.
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.invoice_layouts import TUNING_LOOKS
from docsearch_testkit.invoice_layouts_more import ENGLISH_HEAD, MORE_INVOICES, MORE_LOOKS
from docsearch_testkit.invoice_wordings import Words

MIN_NEW_FORMS: Final = 3
GROUPS: Final[tuple[str, ...]] = (
    "form",
    "serial",
    "number",
    "date_label",
    "currency",
    "seller",
    "seller_name",
    "buyer",
    "buyer_name",
    "tax",
    "buyer_tax",
    "subtotal",
    "vat",
    "total",
    "words",
)


def _form(words: Words, group: str) -> str:
    """A label as printed, without its colon."""
    return str(getattr(words, group)).rstrip(":").strip()


def _old_forms(group: str) -> set[str]:
    return {_form(look.words, group) for look in TUNING_LOOKS.values()}


def _new_forms(group: str) -> set[str]:
    forms = {_form(look.words, group) for look in MORE_LOOKS.values()}
    return {form for form in forms if form and form not in _old_forms(group)}


def test_every_group_has_three_forms_no_older_family_prints() -> None:
    for group in GROUPS:
        assert len(_new_forms(group)) >= MIN_NEW_FORMS, group


def test_there_are_four_more_tuning_families() -> None:
    assert len(MORE_INVOICES) == 4
    assert {family.name for family in MORE_INVOICES} == set(MORE_LOOKS)


def test_one_title_is_split_over_two_lines() -> None:
    assert any(
        look.words.title == "HÓA ĐƠN" and look.words.title2 == "GIÁ TRỊ GIA TĂNG"
        for look in MORE_LOOKS.values()
    )


def test_one_table_heading_is_in_english() -> None:
    assert ENGLISH_HEAD in [look.head for look in MORE_LOOKS.values()]
    assert "Description" in ENGLISH_HEAD
    assert "Amount" in ENGLISH_HEAD


def test_one_address_line_has_no_label() -> None:
    assert any(look.words.address == "" for look in MORE_LOOKS.values())
