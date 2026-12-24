"""Fakes and the index setup of the invoice field pass tests (M15-T27).

A previewer that gives the words of real files, an OCR engine for scans, and a setup that
runs the pass on a real migrated index. Every name and text is invented.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.domain.document_fields import DocumentRecord
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import PageRender, WordBox
from docsearch.fields.base import DocumentReaderRegistry, PageWords
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices import InvoiceReader
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.ocr.base import OcrSettings
from docsearch.services.field_pass import FieldPass, FieldPassCounts
from docsearch.services.field_words import FieldWords
from docsearch.services.preview_boxes import PageBoxes
from tests.unit.fields.invoices.page_builder import SAMPLE_INVOICE, page_of
from tests.unit.services._field_seed import add_file, add_real_file, connect_to, open_db

FILLER = ([("Trang tiep theo cua tai lieu", 50)],)
ENGINE_FAILED = "the engine failed on the page"


class DocPreviewer:
    """Gives the words and sizes of each real file's pages; ``on_render`` runs before a render."""

    kind = FileKind.PDF

    def __init__(self) -> None:
        self.pages: dict[Path, list[PageWords]] = {}
        self.rendered: list[tuple[str, int]] = []
        self.on_render: Callable[[], None] | None = None

    def page_count(self, path: Path) -> int:
        return len(self.pages[path])

    def render(self, path: Path, unit_number: int, width_px: int) -> PageRender:
        self.rendered.append((path.name, unit_number))
        if self.on_render is not None:
            self.on_render()
        page = self.pages[path][unit_number - 1]
        return PageRender(
            png=b"", width_pt=page.width_pt, height_pt=page.height_pt, words=page.words
        )


class ScanEngine:
    """An OCR engine that gives the words of each page of the scan, or raises ``error``."""

    name = "scan"

    def __init__(self, words: Sequence[PageWords], error: Exception | None = None) -> None:
        self.words = words
        self.error = error
        self.calls: list[int] = []

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        self.calls.append(page_no)
        if self.error is not None:
            raise self.error
        return self.words[page_no - 1].words


def _invoice_pages(count: int, confidence: float | None) -> tuple[list[str], list[PageWords]]:
    """The text and word boxes of an invoice of ``count`` pages (page 1 is the invoice)."""
    texts: list[str] = []
    pages: list[PageWords] = []
    for number in range(1, count + 1):
        rows = SAMPLE_INVOICE[0] if number == 1 else FILLER
        text, words = page_of(rows, number=number, confidence=confidence)
        texts.append(text.text)
        pages.append(words)
    return texts, pages


class Setup:
    """A folder with an index, a previewer and an engine, and the pass that reads them."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.db = open_db(folder)
        self.conn = open_migrated_index(self.db)
        self.previewer = DocPreviewer()
        self.engine = ScanEngine([])
        self.stop = False
        self.opened: list[IndexConnection] = []

    def connect(self) -> IndexConnection:
        conn = connect_to(self.db)()
        self.opened.append(conn)
        return conn

    def add_text_invoice(self, name: str, *, pages: int = 1) -> int:
        """An invoice with a text layer: its file, its stored pages and its word boxes."""
        texts, words = _invoice_pages(pages, confidence=None)
        return self._add(name, texts, words, ocr_pages=())

    def add_scan_invoice(self, name: str, *, pages: int = 1) -> int:
        """An invoice whose pages were OCR'd: the stored text and the boxes come from OCR."""
        texts, words = _invoice_pages(pages, confidence=90.0)
        self.engine.words = words
        return self._add(name, texts, words, ocr_pages=tuple(range(1, pages + 1)))

    def _add(
        self,
        name: str,
        texts: Sequence[str],
        words: Sequence[PageWords],
        *,
        ocr_pages: Sequence[int],
    ) -> int:
        path = self.folder / name
        path.write_bytes(b"%synthetic invoice")
        self.previewer.pages[path] = list(words)
        return add_real_file(self.conn, path, texts, ocr_pages=ocr_pages)

    def run(self) -> FieldPassCounts:
        registry = DocumentReaderRegistry((ContractReader(), InvoiceReader()))
        words = FieldWords(self.previewer, PageBoxes(self.engine, OcrSettings()))
        return FieldPass(
            self.connect,
            registry,
            should_stop=lambda: self.stop,
            words=words,
        ).run()

    def record(self, file_id: int) -> DocumentRecord | None:
        stored = UnitOfWork(self.conn).fields.get_by_file(file_id)
        return None if stored is None else stored.record

    def close(self) -> None:
        for opened in self.opened:
            opened.close()
        self.conn.close()


def _other(setup: Setup) -> IndexConnection:
    """A second connection to the index, as the app or another run would open."""
    return open_migrated_index(setup.db)


def _link(conn: IndexConnection, pdf_id: int, xml_name: str) -> None:
    """An invoice row with an XML (its own file row, not yet indexed) linked to ``pdf_id``."""
    xml_id = add_file(conn, xml_name, ["xml"], kind="xml", state="pending")
    conn.execute(
        "INSERT INTO invoices (file_id, form, serial, number, issue_date, currency, seller_name, "
        "seller_key, buyer_name, buyer_key, total, total_minor, signature_present, kind, "
        "pdf_file_id) VALUES (?, 'F-01', 'AB/00', '0000001', '2026-01-02', 'VND', 'Seller Co', "
        "'seller co', 'Buyer Co', 'buyer co', '100', 10000, 1, 'invoice', ?)",
        (xml_id, pdf_id),
    )
