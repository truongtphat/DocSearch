"""Actions on a search result (M5-T05): open, show, copy, print, searchable copy, export.

``ActionsViewModel`` holds no Qt. Each action calls one injected collaborator. Work that may
take a while (making a searchable copy, the export) goes through the injected ``runner``, as the
search does. Failures never reach the view as exceptions: they set ``error`` to a catalog key,
and successes set ``notice``. Both are observable.

``ResultActions`` and ``QtClipboard`` (the Qt side) live in ``result_actions`` and are re-exported
here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.models import SearchHit
from docsearch.gui.result_actions import QtClipboard as QtClipboard  # noqa: PLC0414 - re-export (mypy)
from docsearch.gui.result_actions import ResultActions as ResultActions  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_vm import Runner, SearchRequest
from docsearch.ocr.searchable_copy import CopyError
from docsearch.platform.opener import FileShell, PrintUnavailableError
from docsearch.services.export import ExportError, ExportService, TargetExistsError
from docsearch.services.opening import FileMovedError, OpenService

ERROR_MOVED = "error.moved"
ERROR_ACTION = "error.action"
ERROR_COPY = "error.copy"
ERROR_PRINT = "error.print"
ERROR_EXPORT = "error.export"
ERROR_EXPORT_EXISTS = "error.export_exists"
ERROR_EXPORT_EMPTY = "error.export_empty"
ERROR_EXPORT_BROWSE = "error.export_browse"
NOTICE_COPIED_PATH = "action.copied_path"
NOTICE_COPIED_TEXT = "action.copied_text"
NOTICE_COPY_MADE = "action.copy_made"
NOTICE_EXPORTED = "action.exported"

# Which error key an exception gets. The first matching class wins; others use the action's key.
_SPECIFIC_ERRORS: tuple[tuple[type[DocSearchError], str], ...] = (
    (FileMovedError, ERROR_MOVED),
    (TargetExistsError, ERROR_EXPORT_EXISTS),
    (ExportError, ERROR_EXPORT),
    (CopyError, ERROR_COPY),
    (PrintUnavailableError, ERROR_PRINT),
)


class Clipboard(Protocol):
    """Puts text on the clipboard."""

    def set_text(self, text: str) -> None:
        """Replace the clipboard text with ``text``."""
        ...


class CopyBackend(Protocol):
    """The part of ``CopyService`` the actions use."""

    def file_id_for(self, path: Path) -> int | None:
        """The index id of the file under ``path``, or ``None`` when it is not indexed."""
        ...

    def ensure_copy(self, file_id: int) -> Path:
        """Make sure the searchable copy of ``file_id`` exists; return its path."""
        ...


class ActiveSearch(Protocol):
    """The search whose results are shown (``SearchViewModel.active_request``)."""

    @property
    def active_request(self) -> SearchRequest | None:
        """What the shown results came from, or ``None`` when nothing is shown."""
        ...


@dataclass(frozen=True, slots=True)
class Notice:
    """A short success message: a catalog key and a count for its ``{count}`` slot."""

    key: str
    count: int = 0


@dataclass(frozen=True, slots=True)
class _CopyOutcome:
    copy: Path | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class _ExportOutcome:
    rows: int = 0
    error: str | None = None


def error_key(exc: DocSearchError, default: str) -> str:
    """The catalog key for ``exc``; ``default`` when no specific key applies."""
    for error_type, key in _SPECIFIC_ERRORS:
        if isinstance(exc, error_type):
            return key
    return default


class ActionsViewModel:
    """The actions on one result. Every collaborator is injected; nothing here imports Qt."""

    def __init__(
        self,
        *,
        opening: OpenService,
        shell: FileShell,
        copies: CopyBackend,
        export: ExportService,
        clipboard: Clipboard,
        runner: Runner,
        search: ActiveSearch,
    ) -> None:
        self._opening = opening
        self._shell = shell
        self._copies = copies
        self._export = export
        self._clipboard = clipboard
        self._runner = runner
        self._search = search
        self._error: str | None = None
        self._notice: Notice | None = None
        self._changed: Observable[None] = Observable()

    @property
    def error(self) -> str | None:
        """Catalog key of the last failed action, or ``None``."""
        return self._error

    @property
    def notice(self) -> Notice | None:
        """The last successful action's message, or ``None``."""
        return self._notice

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every action outcome; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    # --- actions on one hit ----------------------------------------------------------------
    def open_at_page(self, hit: SearchHit) -> None:
        """Open the file at the hit's page in the viewer."""
        self._attempt(ERROR_ACTION, lambda: self._opening.open_file(hit.file_path, hit.unit_number))

    def load_guide(self, path: Path) -> str | None:
        """The text of the user guide at ``path`` (M8-T15), or ``None`` when it cannot be read.

        A missing guide sets the "moved or deleted" error, like a missing result file; the
        result views show it.
        """
        loaded: list[str] = []
        if not self._attempt(ERROR_ACTION, lambda: loaded.append(self._opening.read_text(path))):
            return None
        return loaded[0]

    def show_in_folder(self, hit: SearchHit) -> None:
        """Select the hit's file in Explorer."""
        self._attempt(
            ERROR_ACTION,
            lambda: self._opening.open_file(hit.file_path, hit.unit_number, in_folder=True),
        )

    def copy_path(self, hit: SearchHit) -> None:
        """Put the full path of the hit's file on the clipboard."""
        self._clipboard.set_text(str(hit.file_path))
        self._succeed(Notice(NOTICE_COPIED_PATH))

    def copy_text(self, hit: SearchHit) -> None:
        """Put the snippet the user sees (plain text, no markup) on the clipboard."""
        self._clipboard.set_text(hit.snippet)
        self._succeed(Notice(NOTICE_COPIED_TEXT))

    def print_file(self, hit: SearchHit) -> None:
        """Print the hit's file with the shell's print verb."""
        self._attempt(ERROR_PRINT, lambda: self._print(hit.file_path))

    def make_searchable_copy(self, hit: SearchHit) -> None:
        """Make the searchable copy of the hit's file in the background, then show it."""
        path = hit.file_path
        self._runner(lambda: self._copy_work(path), self._copy_done)

    # --- export ----------------------------------------------------------------------------
    def export(self, target: Path, *, overwrite: bool = False) -> None:
        """Write the shown results to ``target`` (an .xlsx file) in the background.

        A browse (no search words) is refused with ``error.export_browse`` (M11-T13).
        """
        request = self._search.active_request
        if request is None:
            self._fail(ERROR_EXPORT_EMPTY)
            return
        if request.browse or not request.text.strip():
            self._fail(ERROR_EXPORT_BROWSE)
            return
        self._runner(
            lambda: self._export_work(request, target, overwrite),
            self._export_done,
        )

    # --- internals -------------------------------------------------------------------------
    def _print(self, path: Path) -> None:
        self._opening.require_file(path)
        self._shell.print_file(path)

    def _attempt(self, default_key: str, action: Callable[[], object]) -> bool:
        """Run a quick action on the UI thread; a failure becomes an error key.

        Returns True when the action worked. A success without a message clears the error.
        """
        try:
            action()
        except FileMovedError:
            self._fail(ERROR_MOVED)
        except DocSearchError as exc:
            self._fail(error_key(exc, default_key))
        except OSError:
            self._fail(default_key)
        else:
            self._succeed(None)
            return True
        return False

    def _copy_work(self, path: Path) -> _CopyOutcome:
        """Make the copy. Runs on the worker thread; returns the outcome, never raises."""
        try:
            self._opening.require_file(path)
            file_id = self._copies.file_id_for(path)
            if file_id is None:
                raise CopyError("the file is not in the index", path=path)
            return _CopyOutcome(copy=self._copies.ensure_copy(file_id))
        except FileMovedError:
            return _CopyOutcome(error=ERROR_MOVED)
        except DocSearchError as exc:
            return _CopyOutcome(error=error_key(exc, ERROR_COPY))

    def _copy_done(self, outcome: _CopyOutcome) -> None:
        """Show the finished copy in Explorer (UI thread)."""
        copy = outcome.copy
        if outcome.error is not None or copy is None:
            self._fail(outcome.error or ERROR_COPY)
            return
        if self._attempt(ERROR_ACTION, lambda: self._shell.reveal(copy)):
            self._succeed(Notice(NOTICE_COPY_MADE))

    def _export_work(self, request: SearchRequest, target: Path, overwrite: bool) -> _ExportOutcome:
        """Write the workbook. Runs on the worker thread; returns the outcome, never raises."""
        try:
            rows = self._export.export_xlsx(
                request.text,
                target,
                mode=request.mode,
                filters=request.filters,
                overwrite=overwrite,
                match=request.options.match,
                sort=request.options.sort,
                period=request.options.period,
            )
        except DocSearchError as exc:
            return _ExportOutcome(error=error_key(exc, ERROR_EXPORT))
        return _ExportOutcome(rows=rows)

    def _export_done(self, outcome: _ExportOutcome) -> None:
        """Report the outcome of the export (UI thread)."""
        if outcome.error is not None:
            self._fail(outcome.error)
            return
        self._succeed(Notice(NOTICE_EXPORTED, outcome.rows))

    def _succeed(self, notice: Notice | None) -> None:
        self._error = None
        self._notice = notice
        self._changed.notify(None)

    def _fail(self, key: str) -> None:
        self._notice = None
        self._error = key
        self._changed.notify(None)
