"""Tuning invoice families (M15-T19): eight looks that rules may be written against.

Each family is a ``Look`` (arrangement, wording and optional parts, in ``invoice_look``) with a
``Spec`` (rows, rates, currency and the rarer parts). Together they show every feature of the
plan; each family's ``tags`` name the features, and the tests check that every draw of the
family shows each of them. Tuning families may be read by rules; held-out and gate families
never are (see ``invoice_held_out`` and ``invoice_gate``).
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Final

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_content import (
    OLD_FORM_DIGITS,
    OLD_PAPERS,
    InvoiceFamily,
    Spec,
    Style,
    draw_invoice,
)
from docsearch_testkit.invoice_layouts_draw import render
from docsearch_testkit.invoice_look import Look
from docsearch_testkit.invoice_page import PageDraft
from docsearch_testkit.invoice_wordings import (
    BIDS,
    BILINGUAL,
    LETTERHEAD,
    NO_HEADING,
    PEOPLE,
    SLASH,
    VI,
)

TUNING_LOOKS: Final[dict[str, Look]] = {
    "inv_two_column": Look(
        words=BILINGUAL,
        parties="above",
        boxed=True,
        ids="box",
        marker="đ",
        currency_line=False,
        numbers_right=True,
        column_numbers=True,
        signature=True,
        signed=True,
        payment=True,
        words_capital=True,
    ),
    "inv_side_by_side": Look(
        words=BIDS,
        parties="beside",
        label_left=False,
        style=Style.COMMA,
        marker="VND",
        ids="line",
        joined_serial=True,
        date="words_bilingual",
        totals="block",
        currency_line=False,
        tax_spaced=True,
        distractors=("lookup",),
        unit_column=False,
        words_capital=True,
        words_period=True,
    ),
    "inv_stacked_right": Look(
        words=SLASH,
        parties="above",
        boxed=True,
        ids="stacked",
        joined_serial=True,
        zeros=False,
        date="bilingual",
        totals="per_rate",
        distractors=("bank",),
        currency_line=False,
        numbers_right=True,
        signature=True,
    ),
    "inv_foreign_usd": Look(
        words=PEOPLE,
        parties="above",
        label_left=False,
        date="slash",
        totals="block",
        style=Style.FOREIGN,
        marker="USD",
        numbers_right=True,
        signature=True,
        signed=True,
        payment=True,
        person_line="name",
        words_capital=True,
    ),
    "inv_two_pages": Look(
        words=VI,
        parties="above",
        boxed=True,
        seller_head="inline",
        ids="box",
        distractors=("phone",),
        two_pages=True,
        column_numbers=True,
        signature=True,
        payment=True,
    ),
    "inv_old_form": Look(
        words=NO_HEADING,
        parties="above",
        boxed=True,
        seller_head="inline",
        date="slash",
        old_form=True,
        zeros=False,
        currency_line=False,
        signature=True,
    ),
    "inv_letterhead": Look(
        words=LETTERHEAD,
        parties="above",
        seller_head="letterhead",
        ids="line",
        joined_serial=True,
        marker="VNĐ",
        currency_line=False,
        style=Style.COMMA,
        wrapped_address=True,
    ),
    "inv_compact_mixed": Look(
        words=PEOPLE,
        parties="above",
        label_left=False,
        boxed=True,
        ids="stacked",
        date="slash",
        totals="block",
        style=Style.COMMA,
        marker="VND",
        tax_spaced=True,
        distractors=("lookup", "phone", "bank"),
        numbers_right=True,
        signature=True,
        signed=True,
        payment=True,
        provider=True,
        person_line="empty",
        words_capital=True,
    ),
}

TUNING_SPECS: Final[dict[str, Spec]] = {
    "inv_two_column": Spec(rows=5, rates=("10%", "8%")),
    "inv_side_by_side": Spec(rows=3),
    "inv_stacked_right": Spec(rows=6, rates=("10%", "8%", "5%")),
    "inv_foreign_usd": Spec(rows=4, rates=("10%", "0%"), currency="USD", discount=True),
    "inv_two_pages": Spec(rows=12),
    "inv_old_form": Spec(rows=3, number_digits=OLD_FORM_DIGITS),
    "inv_letterhead": Spec(rows=4, rates=("8%",), personal_buyer=True),
    "inv_compact_mixed": Spec(rows=8, rates=("10%", "8%"), discount=True, branch=True),
}

TUNING_TAGS: Final[dict[str, str]] = {
    "inv_two_column": (
        "seller_above label_left boxes bilingual ids_box zeros date_words totals_rows "
        "amount_dot marker_dong tax_plain no_currency_line numbers_right column_numbers "
        "words_capital signature signing_date payment_method"
    ),
    "inv_side_by_side": (
        "seller_beside label_above no_box ids_line joined_serial zeros "
        "date_words_bilingual totals_block amount_comma marker_vnd tax_spaced distract_lookup "
        "no_currency_line no_unit_column words_capital words_period"
    ),
    "inv_stacked_right": (
        "seller_above label_left boxes slash_labels ids_stacked joined_serial no_zeros "
        "date_bilingual totals_per_rate rate_on_vat_line amount_dot marker_none tax_plain "
        "distract_bank no_currency_line numbers_right signature"
    ),
    "inv_foreign_usd": (
        "seller_above label_above no_box ids_line zeros date_slash totals_block "
        "foreign_decimals marker_usd usd discount buyer_person_line numbers_right signature "
        "signing_date payment_method words_capital"
    ),
    "inv_two_pages": (
        "seller_above label_left boxes vi_only ids_box zeros date_words totals_rows amount_dot "
        "tax_plain distract_phone two_pages name_on_heading column_numbers payment_method "
        "signature"
    ),
    "inv_old_form": (
        "seller_above label_left boxes name_on_heading ids_line old_form no_zeros date_slash "
        "totals_rows amount_dot marker_none tax_plain no_currency_line signature"
    ),
    "inv_letterhead": (
        "letterhead seller_above label_left no_box ids_line joined_serial date_words totals_rows "
        "amount_comma marker_vnde no_currency_line tax_plain wrapped_address personal_buyer"
    ),
    "inv_compact_mixed": (
        "seller_above label_above boxes ids_stacked zeros date_slash totals_block amount_comma "
        "marker_vnd tax_spaced discount branch distract_lookup distract_phone distract_bank "
        "buyer_person_line words_capital numbers_right signature signing_date payment_method "
        "provider_line"
    ),
}


def _draw(look: Look, spec: Spec, rng: random.Random) -> tuple[PageDraft, ...]:
    """One document of a family: an old paper form takes its year from the serial."""
    if not look.old_form:
        return render(look, draw_invoice(rng, spec), rng)
    paper = rng.choice(OLD_PAPERS)
    inv = draw_invoice(rng, replace(spec, year=paper.year))
    return render(look, inv, rng, (paper.form, paper.serial))


def _family(name: str) -> InvoiceFamily:
    look = TUNING_LOOKS[name]
    spec = TUNING_SPECS[name]

    def layout(rng: random.Random) -> tuple[PageDraft, ...]:
        return _draw(look, spec, rng)

    return InvoiceFamily(
        name=name,
        split=Split.TUNING,
        doc_type=DocumentType.INVOICE,
        tags=frozenset(TUNING_TAGS[name].split()),
        layout=layout,
    )


TUNING_INVOICES: Final[tuple[InvoiceFamily, ...]] = tuple(_family(name) for name in TUNING_LOOKS)
