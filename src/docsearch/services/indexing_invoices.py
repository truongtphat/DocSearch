"""E-invoice indexing (M13-T06): read an invoice once, run its checks, store it with its page.

``InvoiceIndexer.prepare`` reads the XML (``read_einvoice``), runs the checks and renders the
text; nothing is written. ``after_hook`` returns the callable the writer runs inside the same
transaction as the page and the file row, so the invoice, its lines, rates and flags, the page
and the row commit together or not at all. Refusals and bad content raise the reader's errors;
the events code records them as failures (``xml_unsafe`` / ``einvoice_invalid``).

``full_registry()`` is the extractor registry every service indexes with: the shipped
extractors plus the e-invoice plugin. Services are the only layer that joins the reader, the
checks and the repository.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.extractors import builtin_registry
from docsearch.extractors.base import ExtractorRegistry
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.invoices.checks import CheckContext, InvoiceCheckRegistry, builtin_check_registry
from docsearch.invoices.extractor import EInvoiceExtractor
from docsearch.invoices.render import render_text
from docsearch.invoices.xml_reader import ReadOutcome, read_einvoice
from docsearch.services.indexing_writes import AfterWrite


@dataclass(frozen=True, slots=True)
class PreparedInvoice:
    """One invoice read from its file: the parsed values, its check flags and the indexed text."""

    invoice: EInvoice
    flags: tuple[InvoiceFlag, ...]
    text: str


class InvoiceIndexer:
    """Reads, checks and stores e-invoices. ``today`` is injected: checks never read a clock."""

    def __init__(self, checks: InvoiceCheckRegistry, today: Callable[[], date]) -> None:
        self._checks = checks
        self._today = today

    def prepare(self, path: Path) -> PreparedInvoice:
        """Read ``path`` once and run the checks. Raises when the file is not an invoice."""
        result = read_einvoice(path)
        if result.outcome is not ReadOutcome.INVOICE or result.invoice is None:
            raise EInvoiceInvalidError("not_invoice")
        flags = self._checks.run(result.invoice, CheckContext(today=self._today()))
        return PreparedInvoice(result.invoice, flags, render_text(result.invoice))

    def check_other(self, path: Path) -> None:
        """Refuse other XML that is unsafe or malformed; other XML that is well formed passes.

        The result of the read is not used: a file sniffed as other XML is indexed as such, with
        no invoice rows. Raises the reader's errors (``xml_unsafe``, ``einvoice_invalid``).
        """
        read_einvoice(path)

    def store(self, uow: UnitOfWork, file_id: int, prepared: PreparedInvoice) -> None:
        """Replace the invoice of ``file_id`` inside the open transaction of ``uow``."""
        uow.invoices.replace_for_file(file_id, prepared.invoice, prepared.flags)

    def after_hook(self, prepared: PreparedInvoice) -> AfterWrite:
        """The writer hook that stores ``prepared`` for the file it is given."""

        def hook(uow: UnitOfWork, file_id: int) -> None:
            self.store(uow, file_id, prepared)

        return hook


def default_invoice_indexer() -> InvoiceIndexer:
    """An indexer with the built-in checks and the real calendar date."""
    return InvoiceIndexer(builtin_check_registry(), date.today)


def full_registry() -> ExtractorRegistry:
    """A new registry: the shipped extractors plus the e-invoice plugin."""
    registry = builtin_registry()
    registry.register(EInvoiceExtractor())
    return registry
