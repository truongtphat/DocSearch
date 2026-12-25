"""Actions of the invoices view (M13-T10) that run outside the list: open and export.

Each function returns the catalog key of its error (None or a notice when it worked); none of them
raises. Only the class name of an error is logged, never a path, an amount or a text.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.gui.viewmodels.invoice_ports import InvoiceOpener
from docsearch.services.export import TargetExistsError
from docsearch.services.opening import FileMovedError

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

ERROR_MOVED: Final = "error.moved"
ERROR_ACTION: Final = "error.action"
ERROR_EXPORT: Final = "error.export"
ERROR_EXPORT_EXISTS: Final = "error.export_exists"
ERROR_EXPORT_EMPTY: Final = "error.export_empty"
OPEN_PAGE: Final = 1
_PROBE_LIMIT: Final = 1

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ExportOutcome:
    """The result of an export: the invoices written, or the catalog key of the error."""

    count: int = 0
    error: str | None = None


def log_failure(exc: DocSearchError) -> None:
    """Log the class name of ``exc`` only."""
    _LOG.warning("invoice action failed: %s", type(exc).__name__)


def open_error(opener: InvoiceOpener, path: Path, *, in_folder: bool) -> str | None:
    """Open ``path`` at page 1 (or select it in Explorer); the error key, or None on success."""
    try:
        opener.open_file(path, OPEN_PAGE, in_folder=in_folder)
    except FileMovedError:
        return ERROR_MOVED
    except DocSearchError as exc:
        log_failure(exc)
        return ERROR_ACTION
    return None


class _Counted(Protocol):
    """A page of a list: only its total is needed here."""

    @property
    def total(self) -> int:
        """How many rows match, not only the page."""
        ...


class ListingSource[Q: DataclassInstance](Protocol):
    """The part of a list service that the export needs (invoices and contracts, M15-T11)."""

    def list(self, query: Q) -> _Counted:
        """One page of the rows matching ``query``."""
        ...

    def export_xlsx(self, query: Q, target: Path, *, overwrite: bool = False) -> int:
        """Write every row matching ``query`` to ``target``; return how many."""
        ...


def export_outcome[Q: DataclassInstance](
    source: ListingSource[Q],
    query: Q,
    target: Path,
    *,
    overwrite: bool,
    probe: Callable[[Q], Q] | None = None,
) -> ExportOutcome:
    """Write every row of ``query`` to ``target``; nothing is written when none matches.

    ``probe`` gives the one-row query of the emptiness check; by default the query's ``limit``
    is set to one (the invoice list keeps its limit in its base query, so it passes its own).
    """
    try:
        if source.list(_probe(query, probe)).total == 0:
            return ExportOutcome(error=ERROR_EXPORT_EMPTY)
        return ExportOutcome(count=source.export_xlsx(query, target, overwrite=overwrite))
    except DocSearchError as exc:
        log_failure(exc)
        return ExportOutcome(error=_export_error(exc))


def _probe[Q: DataclassInstance](query: Q, probe: Callable[[Q], Q] | None) -> Q:
    if probe is not None:
        return probe(query)
    return replace(query, limit=_PROBE_LIMIT)


def _export_error(exc: DocSearchError) -> str:
    return ERROR_EXPORT_EXISTS if isinstance(exc, TargetExistsError) else ERROR_EXPORT
