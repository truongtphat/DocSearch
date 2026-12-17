"""Integration: invoice links follow PDF adds, renames and deletes across indexing runs (M13-T07).

Uses the real indexing service and the synthetic e-invoice set (T02). Every good and broken
invoice has a PDF with the same stem, so after the first run each one is linked by ``stem``.
The scenario then renames, deletes and copies one PDF and checks the link after each run.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.invoice import PdfLink
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.services.indexing import IndexingService
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices

_TARGET = "good_01_single_rate"


def _fold() -> Callable[[str], str]:
    return Normalizer(builtin_packs()).normalize_for_search


def _run(root: Path, db: Path) -> None:
    IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db)).run(
        RunKind.MANUAL
    )


def _pdf_id(db: Path, path: Path) -> int:
    conn = open_migrated_index(db)
    try:
        record = FileRepository(conn).get_by_path(path)
        assert record is not None and record.id is not None, path.name
        return record.id
    finally:
        conn.close()


def _link(db: Path, xml_path: Path) -> tuple[int | None, str]:
    conn = open_migrated_index(db)
    try:
        record = FileRepository(conn).get_by_path(xml_path)
        assert record is not None and record.id is not None, xml_path.name
        stored = InvoiceRepository(conn, _fold()).get_by_file(record.id)
        assert stored is not None, xml_path.name
        return stored.pdf_file_id, stored.pdf_link
    finally:
        conn.close()


def _good_and_broken(dataset: EInvoiceSet) -> list[Path]:
    return [dataset.root / item.path for item in dataset.files if item.group in ("good", "broken")]


def _assert_others_stem(db: Path, xml_paths: list[Path], skip: Path) -> None:
    for xml_path in xml_paths:
        if xml_path == skip:
            continue
        assert _link(db, xml_path)[1] == PdfLink.STEM, xml_path.name


def test_links_follow_pdf_renames_deletes_and_copies(tmp_path: Path) -> None:
    root = tmp_path / "docs"
    db = tmp_path / "index.db"
    dataset = generate_einvoices(root, seed=13)
    xml_paths = _good_and_broken(dataset)
    target_xml = root / "good" / f"{_TARGET}.xml"
    target_pdf = root / "good" / f"{_TARGET}.pdf"
    original = target_pdf.read_bytes()

    # First run: every good and broken invoice is linked by its stem PDF.
    _run(root, db)
    assert len(xml_paths) == 22
    for xml_path in xml_paths:
        pdf_path = xml_path.with_suffix(".pdf")
        assert _link(db, xml_path) == (_pdf_id(db, pdf_path), PdfLink.STEM), xml_path.name

    # Rename the PDF to a name without the number: the invoice is linked by its text.
    renamed = root / "good" / "renamed_copy.pdf"
    target_pdf.rename(renamed)
    _run(root, db)
    assert _link(db, target_xml) == (_pdf_id(db, renamed), PdfLink.TEXT)
    _assert_others_stem(db, xml_paths, skip=target_xml)

    # Delete it: no candidate is left, so the invoice has no PDF.
    renamed.unlink()
    _run(root, db)
    assert _link(db, target_xml) == (None, PdfLink.NONE)
    _assert_others_stem(db, xml_paths, skip=target_xml)

    # Two copies with the same text: several candidates, no link.
    (root / "good" / "copy_one.pdf").write_bytes(original)
    (root / "good" / "copy_two.pdf").write_bytes(original)
    _run(root, db)
    assert _link(db, target_xml) == (None, PdfLink.SEVERAL)
    _assert_others_stem(db, xml_paths, skip=target_xml)

    # The PDF comes back under the stem name: the stem link wins over the copies.
    target_pdf.write_bytes(original)
    _run(root, db)
    assert _link(db, target_xml) == (_pdf_id(db, target_pdf), PdfLink.STEM)
    _assert_others_stem(db, xml_paths, skip=target_xml)
