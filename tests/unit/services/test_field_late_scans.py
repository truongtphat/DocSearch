"""Late scans (M15-T29): a scan whose OCR text arrives after its XML was indexed is linked by the
field pass, is not read, and counts once. Names, numbers and text are invented.

The XML rows and the scans are inserted into a migrated index; the fake reader gives no fields,
or the identity and total of one invoice for the scans that are read. No file is opened.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.document_fields import DocumentType, ReadField
from docsearch.domain.enums import FileKind
from docsearch.domain.invoice import EInvoice, InvoiceSort, Party, PdfLink
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceSource
from docsearch.fields.base import DocumentReaderRegistry, DocumentText
from docsearch.index.db import IndexConnection
from docsearch.index.invoice_list_repository import InvoiceListRepository, ListFilters
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_pass import FieldPass, FieldPassCounts
from docsearch.services.invoice_links import InvoiceLinker
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer
from tests.unit.index.field_support import amount_read, date_read, text_read
from tests.unit.services._field_seed import (
    add_real_file,
    connect_to,
    open_db,
    read_note,
    record_count,
)

NORMALIZE: Final = Normalizer(builtin_packs()).normalize_for_search
SERIAL: Final = "C24TAA"
NUMBER: Final = "77"
TOTAL: Final = Decimal("1100")
ISSUE: Final = date(2026, 3, 1)


class FakeInvoices:
    """A reader that claims every document and gives ``fields`` for each of them."""

    doc_type = DocumentType.INVOICE
    needs_words = False

    def __init__(self, fields: tuple[ReadField, ...] = ()) -> None:
        self._fields = fields

    def recognise(self, doc: DocumentText) -> bool:
        return True

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        return self._fields


def _identity_fields() -> tuple[ReadField, ...]:
    """The serial, number, date, currency and total of the invoice, all read sure."""
    return (
        text_read("invoice_serial", SERIAL),
        text_read("invoice_number", NUMBER),
        date_read("issue_date", ISSUE),
        text_read("currency", "VND"),
        amount_read("total", TOTAL),
    )


def _invoice(number: str = NUMBER) -> EInvoice:
    return EInvoice(
        form="1",
        serial=SERIAL,
        number=number,
        issue_date=ISSUE,
        currency="VND",
        seller=Party(name="Cong ty Mot"),
        buyer=Party(name="Khach hang Hai"),
        lines=(),
        rate_summaries=(),
        subtotal=None,
        vat_total=None,
        discount_total=None,
        total=TOTAL,
        total_in_words=None,
    )


def _text_of(number: str = NUMBER) -> str:
    return f"Ky hieu: {SERIAL} So: {number}"


class StopAt:
    """A stop test that says no until it is asked for the ``at``-th time, and yes after that."""

    def __init__(self, at: int) -> None:
        self._at = at
        self._asked = 0

    def __call__(self) -> bool:
        self._asked += 1
        return self._asked >= self._at


class Env:
    """A migrated index in a folder of the test; files are inserted, nothing is opened."""

    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path
        self.db = open_db(tmp_path)
        self.conn: IndexConnection = open_migrated_index(self.db)
        self.connect: Callable[[], IndexConnection] = connect_to(self.db)

    def _file(
        self,
        folder: str,
        name: str,
        pages: list[str],
        *,
        kind: str = "pdf",
        ocr_pages: tuple[int, ...] = (),
    ) -> int:
        """A real file of the test folder (stat taken as the pass needs it) with its pages."""
        path = self.root / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%synthetic")
        return add_real_file(self.conn, path, pages, kind=kind, ocr_pages=ocr_pages)

    def add_xml(self, folder: str, name: str, number: str = NUMBER) -> int:
        """An e-invoice XML in ``folder``, with its invoice row (no link yet)."""
        xml_id = self._file(folder, name, [], kind=FileKind.EINVOICE.value)
        with UnitOfWork(self.conn) as uow:
            uow.invoices.replace_for_file(xml_id, _invoice(number), ())
        return xml_id

    def add_scan(self, folder: str, name: str, number: str = NUMBER) -> int:
        """A scan whose text came from OCR: finished, with its OCR page."""
        return self._file(folder, name, [_text_of(number)], ocr_pages=(1,))

    def add_waiting_scan(self, folder: str, name: str) -> int:
        """A scan still waiting for OCR: pending, no page yet."""
        file_id = self._file(folder, name, [])
        self.conn.execute("UPDATE files SET state = 'pending' WHERE id = ?", (file_id,))
        self.conn.commit()
        return file_id

    def finish_scan(self, file_id: int, number: str = NUMBER) -> None:
        """The OCR text arrives: the scan is complete and its page is stored from OCR."""
        self.conn.execute("UPDATE files SET state = 'complete' WHERE id = ?", (file_id,))
        self.conn.execute(
            "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, "
            "source) VALUES (?, 1, ?, ?, '', 'ocr')",
            (file_id, _text_of(number), NORMALIZE(_text_of(number))),
        )
        self.conn.commit()

    def run(
        self,
        *,
        should_stop: Callable[[], bool] = lambda: False,
        fields: tuple[ReadField, ...] = (),
    ) -> FieldPassCounts:
        registry = DocumentReaderRegistry((FakeInvoices(fields),))
        return FieldPass(
            self.connect,
            registry,
            should_stop=should_stop,
            links=InvoiceLinker(NORMALIZE),
        ).run()

    def link_of(self, xml_id: int) -> tuple[int | None, str]:
        stored = InvoiceRepository(self.conn, NORMALIZE).get_by_file(xml_id)
        assert stored is not None
        return stored.pdf_file_id, stored.pdf_link

    def list_rows(self) -> tuple[int, tuple[InvoiceSource, ...]]:
        total, rows = InvoiceListRepository(self.conn, NORMALIZE).page(
            ListFilters(),
            sources=ALL_SOURCES,
            needs_checking=False,
            sort=InvoiceSort.DATE_DESC,
            limit=50,
            offset=0,
        )
        return total, tuple(row.source for row in rows)

    def sums(self) -> tuple[int, Decimal]:
        """The count and the total of the one currency line of the list."""
        report = InvoiceListRepository(self.conn, NORMALIZE).totals(
            ListFilters(), sources=ALL_SOURCES, needs_checking=False
        )
        assert len(report.lines) == 1
        return report.lines[0].count, report.lines[0].total

    def close(self) -> None:
        self.conn.close()


@pytest.fixture
def env(tmp_path: Path) -> Env:
    environment = Env(tmp_path)
    yield environment
    environment.close()


def test_a_scan_whose_text_arrives_after_the_xml_is_linked_and_not_read(env: Env) -> None:
    xml = env.add_xml("inv", "a.xml")
    scan = env.add_waiting_scan("inv", "scan.pdf")
    env.run()
    assert env.link_of(xml) == (None, PdfLink.NONE)

    env.finish_scan(scan)
    env.run()

    assert env.link_of(xml) == (scan, PdfLink.TEXT)
    assert read_note(env.conn, scan) is None
    assert record_count(env.conn) == 0
    assert env.list_rows() == (1, (InvoiceSource.XML,))
    assert env.sums() == (1, TOTAL)


def test_two_matching_scans_are_several_and_both_hidden_once_read(env: Env) -> None:
    xml = env.add_xml("inv", "a.xml")
    first = env.add_scan("inv", "copy_one.pdf")
    second = env.add_scan("inv", "copy_two.pdf")

    env.run(fields=_identity_fields())

    assert env.link_of(xml) == (None, PdfLink.SEVERAL)
    assert read_note(env.conn, first) is not None
    assert read_note(env.conn, second) is not None
    assert record_count(env.conn) == 2
    assert env.list_rows() == (1, (InvoiceSource.XML,))
    assert env.sums() == (1, TOTAL)


def test_a_scan_in_another_folder_is_not_linked_by_its_text(env: Env) -> None:
    xml = env.add_xml("inv", "a.xml")
    env.add_scan("other", "scan.pdf")

    env.run()

    assert env.link_of(xml) == (None, PdfLink.NONE)


def test_an_unread_text_pdf_does_not_cause_a_relink(env: Env) -> None:
    xml = env.add_xml("inv", "a.xml")
    env._file("inv", "text.pdf", [_text_of()])

    env.run()

    assert env.link_of(xml) == (None, PdfLink.NONE)


def test_a_stop_between_two_folders_loses_nothing_and_the_next_pass_links_the_rest(
    env: Env,
) -> None:
    first_xml = env.add_xml("a", "a.xml")
    first_scan = env.add_scan("a", "scan_a.pdf")
    second_xml = env.add_xml("b", "b.xml")
    second_scan = env.add_scan("b", "scan_b.pdf")

    env.run(should_stop=StopAt(2))

    assert env.link_of(first_xml) == (first_scan, PdfLink.TEXT)
    assert env.link_of(second_xml) == (None, PdfLink.NONE)
    assert read_note(env.conn, second_scan) is None

    env.run()

    assert env.link_of(second_xml) == (second_scan, PdfLink.TEXT)
    assert read_note(env.conn, first_scan) is None
    assert read_note(env.conn, second_scan) is None
    assert env.list_rows() == (2, (InvoiceSource.XML, InvoiceSource.XML))
