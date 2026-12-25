"""Tests of the tuning and held-out invoice families (M15-T19).

Every family draws its documents from ``random.Random("seed:family:NN")``, so a draw can be
repeated. Each tuning family must show every feature of the plan through its tags; each held-out
family (ids are numbers, never names) must pass the same document checks as the tuning ones.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch_testkit import invoice_gen
from docsearch_testkit.field_truth import (
    CURRENCY,
    TOTAL,
    Split,
    iter_fields,
    read_fields,
)
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_gen import NOT_LEARNED_YET, NOT_LIKE_REAL, generate_invoices
from docsearch_testkit.invoice_held_out import HELD_OUT_INVOICES
from docsearch_testkit.invoice_layouts import TUNING_INVOICES, TUNING_LOOKS
from docsearch_testkit.invoice_layouts_more import MORE_INVOICES
from docsearch_testkit.invoice_layouts_third import MOVED_INVOICES
from docsearch_testkit.invoice_look_alikes import TUNING_INVOICE_LOOK_ALIKES
from docsearch_testkit.invoice_page import pages_pdf
from docsearch_testkit.invoice_real_families import (
    REAL_FAMILIES,
    REAL_INVOICES,
    REAL_LOOK_ALIKES,
)
from tests.unit.testkit.invoice_features import CHECKS
from tests.unit.testkit.invoice_probe import check_draft, draw_document, printed_problems

DRAWS = 4
MIN_WORDINGS = 5
REQUIRED_FEATURES: frozenset[str] = frozenset(
    {
        "letterhead",
        "joined_serial",
        "name_on_heading",
        "buyer_person_line",
        "signature",
        "signing_date",
        "provider_line",
        "payment_method",
        "column_numbers",
        "no_currency_line",
        "rate_on_vat_line",
        "no_unit_column",
        "words_capital",
        "words_period",
        "numbers_right",
        "seller_above",
        "seller_beside",
        "label_left",
        "label_above",
        "no_box",
        "boxes",
        "vi_only",
        "bilingual",
        "slash_labels",
        "ids_line",
        "ids_stacked",
        "ids_box",
        "zeros",
        "no_zeros",
        "date_words",
        "date_slash",
        "date_bilingual",
        "totals_rows",
        "totals_block",
        "totals_per_rate",
        "amount_dot",
        "amount_comma",
        "marker_dong",
        "marker_vnd",
        "marker_vnde",
        "marker_none",
        "foreign_decimals",
        "tax_plain",
        "tax_spaced",
        "distract_lookup",
        "distract_bank",
        "distract_phone",
        "two_pages",
        "old_form",
        "wrapped_address",
    }
)
# Every tuning family: the eight of ``invoice_layouts``, the four of ``invoice_layouts_more`` and
# the twelve realistic families of M15-T32.
ALL_TUNING: tuple[InvoiceFamily, ...] = (*TUNING_INVOICES, *MORE_INVOICES, *REAL_INVOICES)
MOVED_LOOK_ALIKES: tuple[InvoiceFamily, ...] = tuple(
    family for family in MOVED_INVOICES if family.doc_type is None
)
TUNING_LOOK_ALIKE_FAMILIES: tuple[InvoiceFamily, ...] = (
    *TUNING_INVOICE_LOOK_ALIKES,
    *MOVED_LOOK_ALIKES,
    *REAL_LOOK_ALIKES,
)
HELD_OUT_LOOK_ALIKES: tuple[InvoiceFamily, ...] = tuple(
    family for family in HELD_OUT_INVOICES if family.doc_type is None
)


def _draw(family: InvoiceFamily, n: int) -> InvoiceDraft:
    return draw_document(family, n)


def _all_tuning_tags() -> frozenset[str]:
    return frozenset(tag for family in ALL_TUNING for tag in family.tags)


def test_every_required_feature_is_a_tag_of_a_tuning_family() -> None:
    assert _all_tuning_tags() >= REQUIRED_FEATURES


def test_every_tuning_tag_has_a_feature_check() -> None:
    assert _all_tuning_tags() <= frozenset(CHECKS)


@pytest.mark.parametrize("family", ALL_TUNING, ids=lambda item: item.name)
def test_every_draw_shows_each_tag_of_its_family(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        draft = _draw(family, n)
        for tag in sorted(family.tags):
            assert CHECKS[tag](draft), f"draw {n} of {family.name} does not show {tag}"


def test_every_tuning_feature_is_carried_by_some_family() -> None:
    assert _all_tuning_tags() >= frozenset(CHECKS)


def test_the_tuning_families_use_at_least_five_wordings() -> None:
    looks = tuple(TUNING_LOOKS.values())
    sellers = {(look.words.seller, look.words.seller_name) for look in looks}
    totals = {look.words.total for look in looks}
    numbers = {look.words.number for look in looks}
    assert len(sellers) >= MIN_WORDINGS
    assert len(totals) >= MIN_WORDINGS
    assert len(numbers) >= MIN_WORDINGS


def test_the_generator_writes_the_real_family_list(tmp_path: Path) -> None:
    result = generate_invoices(tmp_path / "all", per_family=1, scans_per_family=0)
    expected = (
        len(ALL_TUNING)
        + len(TUNING_INVOICE_LOOK_ALIKES)
        + len(MOVED_INVOICES)
        + len(HELD_OUT_INVOICES)
        + len(REAL_LOOK_ALIKES)
    )
    assert len(result.files) == expected
    assert {item.split for item in result.files} == {Split.TUNING, Split.HELD_OUT}


def test_tuning_families_are_tuning_invoices() -> None:
    assert all(family.split is Split.TUNING for family in ALL_TUNING)
    assert all(family.doc_type is DocumentType.INVOICE for family in ALL_TUNING)


def test_moved_families_are_tuning_and_keep_their_names() -> None:
    assert len(MOVED_INVOICES) == 5
    assert all(family.split is Split.TUNING for family in MOVED_INVOICES)
    assert NOT_LIKE_REAL == ("ho_value_first", "ho_ledger_column", "ho_grid_two_pages")
    assert NOT_LEARNED_YET == ()  # learned by M15-T30: every tuning family is counted
    assert not set(NOT_LIKE_REAL) & set(NOT_LEARNED_YET)


@pytest.mark.parametrize(
    "family", MOVED_INVOICES, ids=[str(index) for index in range(len(MOVED_INVOICES))]
)
def test_a_moved_family_passes_the_document_checks(family: InvoiceFamily, tmp_path: Path) -> None:
    for n in range(2):
        assert check_draft(_draw(family, n), tmp_path) == []


def test_new_held_out_families_come_last_in_the_family_list() -> None:
    families = invoice_gen.ALL_INVOICE_FAMILIES
    assert families[-len(REAL_FAMILIES) :] == REAL_FAMILIES
    before_real = families[: -len(REAL_FAMILIES)]
    assert before_real[-len(HELD_OUT_INVOICES) :] == HELD_OUT_INVOICES
    start = len(TUNING_INVOICES) + len(MORE_INVOICES) + len(TUNING_INVOICE_LOOK_ALIKES)
    assert families[start : start + len(MOVED_INVOICES)] == MOVED_INVOICES


def test_held_out_has_invoices_look_alikes_and_a_two_page_invoice() -> None:
    invoices = [family for family in HELD_OUT_INVOICES if family.doc_type is not None]
    assert len(invoices) >= 6
    assert len(HELD_OUT_LOOK_ALIKES) == 2
    pages = [len(_draw(family, 0).pages) for family in invoices]
    assert 2 in pages


@pytest.mark.parametrize("family", ALL_TUNING, ids=lambda item: item.name)
def test_a_tuning_invoice_is_reproducible_and_passes_its_checks(
    family: InvoiceFamily, tmp_path: Path
) -> None:
    first = _draw(family, 0)
    assert pages_pdf(first.pages) == pages_pdf(_draw(family, 0).pages)
    for n in range(2):
        assert check_draft(_draw(family, n), tmp_path) == []


@pytest.mark.parametrize("family", TUNING_LOOK_ALIKE_FAMILIES, ids=lambda item: item.name)
def test_a_tuning_look_alike_has_no_type_and_no_fields(family: InvoiceFamily) -> None:
    draft = _draw(family, 0)
    assert draft.doc_type is None
    assert draft.fields() == ()


@pytest.mark.parametrize(
    "family", HELD_OUT_INVOICES, ids=[str(index) for index in range(len(HELD_OUT_INVOICES))]
)
def test_a_held_out_family_passes_the_document_checks(
    family: InvoiceFamily, tmp_path: Path
) -> None:
    for n in range(2):
        assert check_draft(_draw(family, n), tmp_path) == []


@pytest.mark.parametrize(
    "family", HELD_OUT_INVOICES, ids=[str(index) for index in range(len(HELD_OUT_INVOICES))]
)
def test_a_held_out_draw_has_a_field_for_every_printed_passage(family: InvoiceFamily) -> None:
    for n in range(DRAWS):
        assert printed_problems(_draw(family, n)) == []


def test_held_out_look_alike_has_no_fields() -> None:
    assert HELD_OUT_LOOK_ALIKES
    assert all(not _draw(family, 0).fields() for family in HELD_OUT_LOOK_ALIKES)


def test_adding_a_family_does_not_change_another_document(tmp_path: Path) -> None:
    before = pages_pdf(_draw(TUNING_INVOICES[0], 0).pages)
    for family in (*HELD_OUT_INVOICES, *TUNING_INVOICES[1:]):
        _draw(family, 0)
    assert pages_pdf(_draw(TUNING_INVOICES[0], 0).pages) == before


def test_the_tuning_set_is_the_same_with_or_without_held_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        invoice_gen, "ALL_INVOICE_FAMILIES", (TUNING_INVOICES[0], HELD_OUT_INVOICES[0])
    )
    alone = generate_invoices(
        tmp_path / "alone", per_family=1, scans_per_family=0, splits=(Split.TUNING,)
    )
    both = generate_invoices(
        tmp_path / "both",
        per_family=1,
        scans_per_family=0,
        splits=(Split.TUNING, Split.HELD_OUT),
    )
    for item in alone.files:
        assert (tmp_path / "alone" / item.path).read_bytes() == (
            tmp_path / "both" / item.path
        ).read_bytes()
    assert {item.split for item in both.files} == {Split.TUNING, Split.HELD_OUT}


def test_scans_have_no_text_layer_and_a_truth_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(invoice_gen, "ALL_INVOICE_FAMILIES", (TUNING_INVOICES[0],))
    result = generate_invoices(
        tmp_path / "set",
        per_family=1,
        scans_per_family=1,
        scan_profiles=("clean_300",),
        splits=(Split.TUNING,),
    )
    scans = [item for item in result.files if item.source is RecordSource.SCAN]
    assert len(scans) == 1
    for item in scans:
        pdf = tmp_path / "set" / item.path
        doc = pymupdf.open(str(pdf))
        try:
            assert all(page.get_text().strip() == "" for page in doc)
        finally:
            doc.close()
        assert read_fields(pdf).source is RecordSource.SCAN
    assert sum(1 for _ in iter_fields(tmp_path / "set")) == len(result.files)


@pytest.mark.parametrize("family", REAL_INVOICES, ids=[family.name for family in REAL_INVOICES])
def test_a_real_draw_has_a_currency_field_exactly_when_its_total_carries_a_marker(
    family: InvoiceFamily,
) -> None:
    """M15-T30 fix round: the marker after a real total is its currency (PDF bytes unchanged)."""
    for n in range(3):
        draft = _draw(family, n)
        totals = [
            text.text
            for page in draft.pages
            for text in page.texts
            if any(piece.name == TOTAL for piece in text.fields)
        ]
        marked = any(text.split()[-1] in ("đ", "đồng", "VND") for text in totals)
        has_currency = any(piece.name == CURRENCY for piece in draft.fields())
        assert totals
        assert has_currency is marked
