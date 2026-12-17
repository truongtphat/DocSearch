"""What the e-invoice reader and checks make of one file, for the accuracy harness (M13-T13).

``Observer.observe`` gives every file exactly one outcome from ``OUTCOMES``: an invoice (with
its check flags), another XML document, or a refusal or failure with its reason code. Errors
are mapped to their codes here and never passed on, so no file is skipped silently. Nothing
from the file is kept beyond the parsed values; the reason is a code, never document text.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final

from docsearch.common.errors import EInvoiceInvalidError, XmlUnsafeError
from docsearch.domain.invoice import EInvoice
from docsearch.invoices.checks import CheckContext, InvoiceCheckRegistry, builtin_check_registry
from docsearch.invoices.xml_reader import ReadOutcome, read_einvoice

OUTCOME_INVOICE: Final = "invoice"
OUTCOME_NOT_INVOICE: Final = "not_invoice"
OUTCOME_XML_UNSAFE: Final = "xml_unsafe"
OUTCOME_INVALID: Final = "einvoice_invalid"
OUTCOME_UNREADABLE: Final = "unreadable"
OUTCOMES: Final = (
    OUTCOME_INVOICE,
    OUTCOME_NOT_INVOICE,
    OUTCOME_XML_UNSAFE,
    OUTCOME_INVALID,
    OUTCOME_UNREADABLE,
)
FAILED_OUTCOMES: Final = (OUTCOME_XML_UNSAFE, OUTCOME_INVALID, OUTCOME_UNREADABLE)
OS_ERROR_REASON: Final = "os_error"


@dataclass(frozen=True, slots=True)
class Expectation:
    """The truth of one file: its group, its expected outcome, its expected flags and invoice.

    ``truth`` is the invoice as written (None for a bad file, or when there is no truth).
    """

    group: str
    expected: str
    flags: tuple[str, ...]
    truth: EInvoice | None


@dataclass(frozen=True, slots=True)
class Observation:
    """What the reader and the checks made of one file.

    Attributes:
        outcome: One of ``OUTCOMES``.
        reason: The reason code of a refusal or failure; empty otherwise.
        invoice: The parsed invoice, only for ``OUTCOME_INVOICE``.
        flags: Distinct codes of the failed checks, in check order; empty for no invoice.
    """

    outcome: str
    reason: str
    invoice: EInvoice | None
    flags: tuple[str, ...]


class Observer:
    """Reads files with the reader and runs the checks. ``today`` and the registry are injected."""

    def __init__(self, today: date, registry: InvoiceCheckRegistry | None = None) -> None:
        self._today = today
        self._registry = builtin_check_registry() if registry is None else registry

    def observe(self, path: Path) -> Observation:
        """Read ``path`` once and report its outcome; never raises for a file."""
        try:
            result = read_einvoice(path)
        except XmlUnsafeError as exc:
            # ``message`` is the code only; ``str`` would append the file path.
            return Observation(OUTCOME_XML_UNSAFE, exc.message, None, ())
        except EInvoiceInvalidError as exc:
            return Observation(OUTCOME_INVALID, exc.message, None, ())
        except OSError:
            return Observation(OUTCOME_UNREADABLE, OS_ERROR_REASON, None, ())
        if result.outcome is not ReadOutcome.INVOICE or result.invoice is None:
            return Observation(OUTCOME_NOT_INVOICE, "", None, ())
        return Observation(OUTCOME_INVOICE, "", result.invoice, self.flags_of(result.invoice))

    def flags_of(self, invoice: EInvoice) -> tuple[str, ...]:
        """The distinct codes of the failed checks of ``invoice``, in check order."""
        flags = self._registry.run(invoice, CheckContext(today=self._today))
        return tuple(dict.fromkeys(item.code for item in flags))
