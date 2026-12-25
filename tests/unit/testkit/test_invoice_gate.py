"""Tests of the gate invoice families and of the invoice command line (M15-T19).

The gate is written only when asked for (``splits`` names ``Split.GATE`` or ``--gate``). Gate
families are measured through this module, so their ids are numbers and never names.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch_testkit import invoice_gen
from docsearch_testkit.__main__ import main
from docsearch_testkit.field_truth import (
    CURRENCY,
    INVOICE_FORM,
    TOTAL,
    Split,
    read_fields,
)
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_gate import GATE_INVOICES
from docsearch_testkit.invoice_gen import generate_invoices
from docsearch_testkit.invoice_held_out import HELD_OUT_INVOICES
from docsearch_testkit.invoice_layouts import TUNING_INVOICES
from docsearch_testkit.invoice_layouts_more import MORE_INVOICES
from docsearch_testkit.invoice_layouts_third import MOVED_INVOICES
from docsearch_testkit.invoice_look_alikes import TUNING_INVOICE_LOOK_ALIKES
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder
from docsearch_testkit.pdf_bytes import MARGIN
from tests.unit.testkit.invoice_probe import check_draft, draw_document, printed_problems

GATE_DRAWS = 3
GATE_LOOK_ALIKES: tuple[InvoiceFamily, ...] = tuple(
    family for family in GATE_INVOICES if family.doc_type is None
)
MARK_MESSAGE = "a total with a mark has no currency field"
FORM_MESSAGE = "a form label or joined serial has no form field"


@pytest.mark.parametrize(
    "family", GATE_INVOICES, ids=[str(index) for index in range(len(GATE_INVOICES))]
)
def test_a_gate_draw_has_a_field_for_every_printed_passage(family: InvoiceFamily) -> None:
    for n in range(GATE_DRAWS):
        assert printed_problems(draw_document(family, n)) == []


def _probe_draft(pieces: tuple[FieldPiece, ...], text: str) -> InvoiceDraft:
    page = PageBuilder()
    page.text(MARGIN, 100.0, text, *pieces)
    return InvoiceDraft("probe", Split.GATE, DocumentType.INVOICE, (page.build(),))


def test_the_printed_check_finds_a_total_mark_with_no_currency_field() -> None:
    total = FieldPiece(TOTAL, Decimal(1000), "1,000 VND")
    missing = printed_problems(_probe_draft((total,), "Tổng 1,000 VND"))
    assert MARK_MESSAGE in missing
    present = FieldPiece(CURRENCY, "VND", "VND")
    complete = printed_problems(_probe_draft((total, present), "Tổng 1,000 VND"))
    assert MARK_MESSAGE not in complete


def test_the_printed_check_finds_a_form_label_with_no_form_field() -> None:
    assert FORM_MESSAGE in printed_problems(_probe_draft((), "Mẫu số: 1"))
    form = FieldPiece(INVOICE_FORM, "1", "1")
    assert FORM_MESSAGE not in printed_problems(_probe_draft((form,), "Mẫu số: 1"))


@pytest.mark.parametrize(
    "family", GATE_INVOICES, ids=[str(index) for index in range(len(GATE_INVOICES))]
)
def test_a_gate_family_passes_the_document_checks(family: InvoiceFamily, tmp_path: Path) -> None:
    for n in range(2):
        assert check_draft(draw_document(family, n), tmp_path) == []


def test_a_gate_look_alike_has_no_type_and_no_fields() -> None:
    assert GATE_LOOK_ALIKES
    for family in GATE_LOOK_ALIKES:
        draft = draw_document(family, 0)
        assert draft.doc_type is None
        assert draft.fields() == ()


def test_gate_files_are_not_written_unless_asked_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    families = (TUNING_INVOICES[0], HELD_OUT_INVOICES[0], GATE_INVOICES[0])
    monkeypatch.setattr(invoice_gen, "ALL_INVOICE_FAMILIES", families)
    result = generate_invoices(tmp_path / "default", per_family=1, scans_per_family=0)
    assert {item.split for item in result.files} == {Split.TUNING, Split.HELD_OUT}
    assert not (tmp_path / "default" / "gate").exists()


def test_gate_families_keep_their_place_in_the_family_list() -> None:
    families = invoice_gen.ALL_INVOICE_FAMILIES
    start = families.index(GATE_INVOICES[0])
    assert families[start : start + len(GATE_INVOICES)] == GATE_INVOICES
    assert start == len(TUNING_INVOICES) + len(MORE_INVOICES) + len(
        TUNING_INVOICE_LOOK_ALIKES
    ) + len(MOVED_INVOICES)


def test_gate_set_holds_only_the_gate_families(tmp_path: Path) -> None:
    result = generate_invoices(
        tmp_path / "gate", per_family=1, scans_per_family=0, splits=(Split.GATE,)
    )
    assert {item.split for item in result.files} == {Split.GATE}
    assert len(result.files) == len(GATE_INVOICES)
    for item in result.files:
        truth = read_fields(tmp_path / "gate" / item.path)
        assert truth.split is Split.GATE
        assert truth.source is RecordSource.TEXT


def test_invoice_arguments_are_checked(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="negative"):
        generate_invoices(tmp_path / "a", per_family=-1)
    with pytest.raises(ValueError, match="scans per family"):
        generate_invoices(tmp_path / "b", per_family=1, scans_per_family=2)
    with pytest.raises(ValueError, match="unknown scan profile"):
        generate_invoices(tmp_path / "c", per_family=1, scan_profiles=("no_such_profile",))
    with pytest.raises(ValueError, match="at least one split"):
        generate_invoices(tmp_path / "d", per_family=1, splits=())


def test_cli_writes_the_default_set_and_prints_one_summary_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    families = (TUNING_INVOICES[0], TUNING_INVOICE_LOOK_ALIKES[0], HELD_OUT_INVOICES[0])
    monkeypatch.setattr(invoice_gen, "ALL_INVOICE_FAMILIES", families)
    code = main(["invoice-pdfs", "--out", str(tmp_path), "--per-family", "1", "--scans", "0"])
    assert code == 0
    output = capsys.readouterr().out.strip().splitlines()
    assert output == ["generated 3 files (1 tuning, 1 held out, 1 look-alikes)"]
    assert not (tmp_path / "gate").exists()


def test_cli_gate_flag_writes_only_the_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        ["invoice-pdfs", "--out", str(tmp_path), "--gate", "--per-family", "1", "--scans", "0"]
    )
    assert code == 0
    assert capsys.readouterr().out.strip() == f"generated {len(GATE_INVOICES)} gate files"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["gate", "invoice_set.json"]


def test_cli_refuses_more_scans_than_documents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["invoice-pdfs", "--out", str(tmp_path), "--per-family", "1", "--scans", "2"])
    assert code == 2
    assert "error:" in capsys.readouterr().err
