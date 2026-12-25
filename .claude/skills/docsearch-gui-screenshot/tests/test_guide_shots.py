"""Tests for the user-guide picture tool."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import guide_shots  # noqa: E402 - the harness lives in ../scripts, not in a package

from docsearch.common.errors import DocSearchError  # noqa: E402

pytestmark = pytest.mark.gui

GUIDE_SCREENS = ("search", "overview", "invoices", "contracts", "log")


def test_the_names_are_the_ones_the_guides_link_to() -> None:
    docs = Path(__file__).resolve().parents[4] / "docs"
    for lang, guide in (("vi", "user-guide.vi.md"), ("en", "user-guide.md")):
        text = (docs / guide).read_text(encoding="utf-8")
        for screen in GUIDE_SCREENS:
            assert f"img/gui/{guide_shots.file_name(screen, lang)})" in text


def test_the_extra_files_are_invoices_with_a_pdf_copy_and_one_damaged_file(tmp_path: Path) -> None:
    (tmp_path / guide_shots.DAMAGED_FILE).parent.mkdir()
    guide_shots.add_guide_files(tmp_path)
    folder = tmp_path / guide_shots.INVOICE_FOLDER
    xml = {p.stem for p in folder.glob("*.xml")}
    assert len(xml) == 13
    pdf_only = {p.stem for p in folder.glob("*.pdf")} - xml
    assert pdf_only == {
        guide_shots.PDF_INVOICE_NAME.format(index=index)[: -len(".pdf")] for index in (1, 2, 3)
    }
    assert (tmp_path / guide_shots.DAMAGED_FILE).is_file()


def test_the_pdf_invoices_without_xml_are_pdf_files_and_leave_no_scratch_folder(
    tmp_path: Path,
) -> None:
    (tmp_path / guide_shots.DAMAGED_FILE).parent.mkdir()
    guide_shots.add_guide_files(tmp_path)
    folder = tmp_path / guide_shots.INVOICE_FOLDER
    for index in (1, 2, 3):
        pdf = folder / guide_shots.PDF_INVOICE_NAME.format(index=index)
        assert pdf.read_bytes().startswith(b"%PDF-"), pdf.name
        assert not pdf.with_suffix(".xml").exists()
    # The scratch folder of the generator is removed: only the two folders of the archive remain.
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        ["Biên bản", guide_shots.INVOICE_FOLDER]
    )


def test_a_tax_code_in_a_picture_text_is_refused() -> None:
    with pytest.raises(DocSearchError):
        guide_shots.assert_no_tax_code(["Tax code 0312345678", "Party"])
    with pytest.raises(DocSearchError):
        guide_shots.assert_no_tax_code(["Branch 0312345678-001"])
    with pytest.raises(DocSearchError):
        guide_shots.assert_no_tax_code(["Code 0312345678901"])


def test_figures_that_are_not_tax_codes_pass_the_check() -> None:
    guide_shots.assert_no_tax_code(
        [
            "Số: HĐ-2025/018 · Ngày ký: 15/01/2025",
            "Tiền thuê văn phòng 45.000.000 VND",
            "Phụ lục 123456789",
            "031234567890 is twelve digits",
        ]
    )


def test_the_contract_files_of_the_archive_hold_no_tax_code() -> None:
    for doc in guide_shots.CONTRACT_DOCS:
        guide_shots.assert_no_tax_code(guide_shots._archive_text(doc))


def test_end_to_end_writes_the_five_pictures_and_cleans_up(
    tmp_path: Path, run_tool: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    out, work = tmp_path / "out", tmp_path / "work"

    args = ("--out", str(out), "--lang", "en", "--work-parent", str(work))
    done = run_tool("guide_shots.py", *args)

    assert done.returncode == 0, done.stderr
    assert {p.name for p in out.iterdir()} == {f"guide-{screen}-en.png" for screen in GUIDE_SCREENS}
    assert list(work.iterdir()) == []
