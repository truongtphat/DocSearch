"""Unit tests for ``InvoiceLinker`` (M13-T07) on a temporary index with hand-inserted rows.

Synthetic data only: fictional names, serials and tax codes. The PDFs are rows of ``pages``
(their indexed text), so the tests never open a PDF file.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.invoice import EInvoice, Party, PdfLink
from docsearch.index.codec import inserted_row_id
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.invoice_links import InvoiceLinker
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer

_NORMALIZE = Normalizer(builtin_packs()).normalize_for_search
_TAX = "0312345678"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connection = open_migrated_index(tmp_path / "index.db")
    yield connection
    connection.close()


def _invoice(serial: str, number: str, tax_code: str | None) -> EInvoice:
    return EInvoice(
        form="1",
        serial=serial,
        number=number,
        issue_date=date(2026, 3, 1),
        currency="VND",
        seller=Party(name="Công ty Mẫu Một", tax_code=tax_code),
        buyer=Party(name="Khách hàng Hai"),
        lines=(),
        rate_summaries=(),
        subtotal=None,
        vat_total=None,
        discount_total=None,
        total=Decimal("100"),
        total_in_words=None,
    )


class _Scenario:
    """A root with one folder; PDFs carry indexed text, invoices are stored with their rows."""

    def __init__(self, conn: sqlite3.Connection, base: Path) -> None:
        self.conn = conn
        self.folder = base / "invoices"
        cursor = conn.execute("INSERT INTO roots (path) VALUES (?)", (str(base),))
        self.root_id = inserted_row_id(cursor)
        conn.commit()

    def _file(self, path: Path, kind: FileKind, text: str | None) -> int:
        cursor = self.conn.execute(
            "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
            "VALUES (?, ?, 1, 1, ?, ?)",
            (self.root_id, str(path), kind.value, FileState.COMPLETE.value),
        )
        file_id = inserted_row_id(cursor)
        if text is not None:
            self.conn.execute(
                "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, "
                "source) VALUES (?, 1, ?, ?, '', ?)",
                (file_id, text, _NORMALIZE(text), TextSource.TEXT.value),
            )
        self.conn.commit()
        return file_id

    def add_pdf(self, name: str, text: str) -> int:
        return self._file(self.folder / name, FileKind.PDF, text)

    def add_invoice(self, name: str, invoice: EInvoice) -> int:
        """Store the invoice of an XML file; returns the XML file id."""
        file_id = self._file(self.folder / name, FileKind.EINVOICE, None)
        with UnitOfWork(self.conn) as uow:
            uow.invoices.replace_for_file(file_id, invoice, ())
        return file_id

    def relink(self) -> int:
        return InvoiceLinker(_NORMALIZE).relink_folders(self.conn, [self.folder])

    def link_of(self, xml_file_id: int) -> tuple[int | None, str]:
        stored = InvoiceRepository(self.conn, _NORMALIZE).get_by_file(xml_file_id)
        assert stored is not None
        return stored.pdf_file_id, stored.pdf_link


@pytest.fixture
def scenario(conn: sqlite3.Connection, tmp_path: Path) -> _Scenario:
    return _Scenario(conn, tmp_path)


def test_pdf_with_the_xml_stem_is_linked_by_stem(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("a.xml", _invoice("C24TAA", "77", _TAX))
    pdf_id = scenario.add_pdf("a.pdf", "nothing about this invoice")

    assert scenario.relink() == 1
    assert scenario.link_of(xml_id) == (pdf_id, PdfLink.STEM)


def test_stem_match_ignores_the_letter_case_of_the_extension(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("b.xml", _invoice("C24TAA", "78", _TAX))
    pdf_id = scenario.add_pdf("b.PDF", "no numbers here")

    scenario.relink()
    assert scenario.link_of(xml_id) == (pdf_id, PdfLink.STEM)


def test_text_match_by_serial_number_and_tax_code(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("c.xml", _invoice("C24TAA", "77", _TAX))
    scenario.add_pdf("scan.pdf", f"Ký hiệu: C24TAA Số: 78 MST: {_TAX}")
    pdf_id = scenario.add_pdf("copy.pdf", f"Ký hiệu: C24TAA Số: 77 MST: {_TAX}")

    scenario.relink()
    assert scenario.link_of(xml_id) == (pdf_id, PdfLink.TEXT)


def test_text_match_accepts_the_number_zero_padded_to_seven_digits(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("d.xml", _invoice("C24TAA", "77", _TAX))
    pdf_id = scenario.add_pdf("padded.pdf", f"Số: 0000077 C24TAA MST {_TAX}")

    scenario.relink()
    assert scenario.link_of(xml_id) == (pdf_id, PdfLink.TEXT)


def test_text_match_without_seller_tax_code_uses_serial_and_number(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("e.xml", _invoice("C24TAA", "79", None))
    pdf_id = scenario.add_pdf("no_tax.pdf", "Ký hiệu C24TAA Số 79")

    scenario.relink()
    assert scenario.link_of(xml_id) == (pdf_id, PdfLink.TEXT)


def test_two_pdfs_with_the_same_text_give_several_and_no_link(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("f.xml", _invoice("C24TAA", "80", _TAX))
    text = f"Ký hiệu: C24TAA Số: 80 MST: {_TAX}"
    scenario.add_pdf("copy_one.pdf", text)
    scenario.add_pdf("copy_two.pdf", text)

    scenario.relink()
    assert scenario.link_of(xml_id) == (None, PdfLink.SEVERAL)


def test_no_matching_pdf_gives_none(scenario: _Scenario) -> None:
    xml_id = scenario.add_invoice("g.xml", _invoice("C24TAA", "81", _TAX))
    scenario.add_pdf("other.pdf", f"Ký hiệu: K25XYZ Số: 5 MST: {_TAX}")

    scenario.relink()
    assert scenario.link_of(xml_id) == (None, PdfLink.NONE)


def test_stem_pdf_of_one_invoice_is_never_text_linked_to_another(scenario: _Scenario) -> None:
    # Both invoices carry the same serial, number and tax code, so the text of a.pdf matches
    # both. a.pdf is the stem PDF of a.xml only: b.xml must not claim it by text.
    first_id = scenario.add_invoice("a.xml", _invoice("C24TAA", "82", _TAX))
    second_id = scenario.add_invoice("b.xml", _invoice("C24TAA", "82", _TAX))
    pdf_id = scenario.add_pdf("a.pdf", f"Ký hiệu: C24TAA Số: 82 MST: {_TAX}")

    scenario.relink()
    assert scenario.link_of(first_id) == (pdf_id, PdfLink.STEM)
    assert scenario.link_of(second_id) == (None, PdfLink.NONE)
