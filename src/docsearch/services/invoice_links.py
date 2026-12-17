"""Link each stored e-invoice to the PDF that shows it (M13-T07).

``InvoiceLinker.relink_folders`` runs at the end of every indexing run for the folders where an
e-invoice or a PDF was added, changed, moved or deleted. For each invoice of those folders:

1. Stem: the PDF of the same folder named like the XML file (``.pdf``, any letter case).
2. Text: otherwise the PDFs of the folder whose indexed text holds the invoice's serial, number
   and seller tax code (the number also zero-padded to 7 and 8 digits). Exactly one -> ``text``;
   none -> ``none``; several -> ``several`` with no link.

A PDF that is the stem PDF of any invoice of the folder is never claimed by text. The PDF file is
never opened: the index text is enough. Nothing is logged here (the caller logs counts only).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.domain.invoice import PdfLink
from docsearch.index import invoice_link_queries as queries
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.search.fts import quote_text

_PDF_SUFFIX = ".pdf"
_PADDED_WIDTHS = (7, 8)


@dataclass(frozen=True, slots=True)
class _Invoice:
    """An invoice of the folder being relinked: the values the PDF match needs."""

    invoice_id: int
    file_id: int
    path: Path
    serial: str
    number: str
    tax_key: str | None


@dataclass(frozen=True, slots=True)
class _Decision:
    """The link one invoice gets: a PDF file id (or None) and how it was found."""

    invoice_id: int
    pdf_file_id: int | None
    link: PdfLink


def _stem_path(folder: Path, xml_path: Path) -> Path:
    """The PDF path that shares the XML file's name (the exact case is not known here)."""
    return folder / (xml_path.stem + _PDF_SUFFIX)


def _number_forms(number: str) -> tuple[str, ...]:
    """The invoice number as written, then zero-padded to each common width (no duplicates)."""
    forms = (number, *(number.zfill(width) for width in _PADDED_WIDTHS))
    return tuple(dict.fromkeys(forms))


class InvoiceLinker:
    """Sets ``pdf_file_id`` and ``pdf_link`` of the invoices of given folders.

    ``normalize`` is the search normalisation of the enabled language packs, so the terms match
    the indexed text the way the search does.
    """

    def __init__(self, normalize: Callable[[str], str]) -> None:
        self._normalize = normalize

    def relink_folders(self, conn: IndexConnection, folders: Iterable[Path]) -> int:
        """Relink every invoice of ``folders`` (one transaction per folder).

        Returns the number of invoices relinked.
        """
        relinked = 0
        for folder in sorted(set(folders)):
            relinked += self._relink_folder(conn, folder)
        return relinked

    def _relink_folder(self, conn: IndexConnection, folder: Path) -> int:
        with UnitOfWork(conn) as uow:
            # The stream is read to the end before any write on this connection.
            invoices = [_Invoice(*row) for row in uow.invoices.iter_in_folder(folder)]
            if not invoices:
                return 0
            decisions = self._decide(conn, folder, invoices)
            for decision in decisions:
                uow.invoices.set_pdf_link(decision.invoice_id, decision.pdf_file_id, decision.link)
        return len(decisions)

    def _decide(
        self, conn: IndexConnection, folder: Path, invoices: Sequence[_Invoice]
    ) -> list[_Decision]:
        stems = {
            invoice.invoice_id: queries.pdf_by_path(conn, _stem_path(folder, invoice.path))
            for invoice in invoices
        }
        owned = frozenset(pdf_id for pdf_id in stems.values() if pdf_id is not None)
        candidates = [
            pdf_id for pdf_id, _path in queries.pdfs_in_folder(conn, folder) if pdf_id not in owned
        ]
        decisions: list[_Decision] = []
        for invoice in invoices:
            stem = stems[invoice.invoice_id]
            if stem is not None:
                decisions.append(_Decision(invoice.invoice_id, stem, PdfLink.STEM))
            else:
                decisions.append(self._by_text(conn, invoice, candidates))
        return decisions

    def _by_text(
        self, conn: IndexConnection, invoice: _Invoice, candidates: Sequence[int]
    ) -> _Decision:
        texts = self._match_texts(invoice)
        matched = [
            pdf_id
            for pdf_id in candidates
            if any(queries.pdf_has_match(conn, pdf_id, text) for text in texts)
        ]
        if len(matched) == 1:
            return _Decision(invoice.invoice_id, matched[0], PdfLink.TEXT)
        link = PdfLink.SEVERAL if matched else PdfLink.NONE
        return _Decision(invoice.invoice_id, None, link)

    def _match_texts(self, invoice: _Invoice) -> tuple[str, ...]:
        """One FTS match text per number form: serial, number and tax key (serial and number
        only when the seller has no tax key). Terms are normalised and quoted."""
        texts: list[str] = []
        for number in _number_forms(invoice.number):
            terms = [invoice.serial, number]
            if invoice.tax_key:
                terms.append(invoice.tax_key)
            normalized = [self._normalize(term).strip() for term in terms]
            if all(normalized):
                texts.append(" ".join(quote_text(term) for term in normalized))
        return tuple(texts)
