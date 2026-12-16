"""The e-invoice file-type plugin: one searchable text unit per XML invoice (M13-T06).

``EInvoiceExtractor`` satisfies the ``Extractor`` protocol structurally and imports only the
domain and this package, so ``extractors`` and ``services`` stay free of each other's imports.
The indexer reads an invoice once through ``InvoiceIndexer`` and does not stream this plugin;
the plugin serves the other readers of a file (for example the preview) the same text.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.invoices.render import render_text
from docsearch.invoices.xml_reader import ReadOutcome, read_einvoice


class EInvoiceExtractor:
    """Reads an e-invoice (``FileKind.EINVOICE``) as one unit: the rendered invoice text."""

    kind: FileKind = FileKind.EINVOICE
    unit_label: str = "page"

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """True for files sniffed as e-invoices; the extension is not looked at."""
        return sniffed is FileKind.EINVOICE

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield the single unit of the invoice; a file that is not an invoice raises."""
        result = read_einvoice(path)
        if result.outcome is not ReadOutcome.INVOICE or result.invoice is None:
            raise EInvoiceInvalidError("not_invoice")
        yield ExtractedPage(number=1, text=render_text(result.invoice), source=TextSource.TEXT)
