"""View model of the passage pane on the Contracts screen (M15-T26). No Qt: the pane draws it.

``show(path, field)`` loads the page of a read field with its passage marked; ``clear()`` drops it.
The load runs through the injected ``runner`` (on the thread pool in the app, synchronously in the
tests). Every load gets a generation number, and a result that arrives after a newer request was
made is dropped. The same path, field and width asked twice is not loaded again; ``clear`` forgets
the request, so the next ``show`` loads again. The 150 ms wait between a change and the load is the
page's timer, not this module's. Errors become catalog keys (``error``); nothing raises into the UI.

``preparing`` comes from the preview service (``needs_layout``): Word lays a file out on the first
preview of it, and the pane says so while that runs.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.document_fields import ReadField
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.preview_vm import (
    ERROR_MISSING,
    ERROR_PREVIEW,
    PREVIEW_WIDTH_PX,
    render_width,
)
from docsearch.services.preview import PagePreview, PreviewMissingError

_AskedKey = tuple[Path, ReadField, int]


class PassageBackend(Protocol):
    """The part of ``PassageService`` the view model uses."""

    def show(
        self, file_path: Path, field: ReadField, *, width_px: int = PREVIEW_WIDTH_PX
    ) -> PagePreview:
        """The page of ``field`` with its passage marked; raises ``DocSearchError`` subclasses."""
        ...


class LayoutProbe(Protocol):
    """The part of ``PreviewService`` the view model uses: is a Word layout still to be made?"""

    def needs_layout(self, file_path: Path) -> bool:
        """True when a Word file must first be laid out by Word (no cached PDF yet)."""
        ...


@dataclass(frozen=True, slots=True)
class _Loaded:
    """The result of one load: the page, or the catalog key of why there is none."""

    preview: PagePreview | None
    error: str | None = None


class PassageViewModel:
    """The page of the chosen field, with its passage marked, or the reason there is none."""

    def __init__(self, *, service: PassageBackend, layout: LayoutProbe, runner: Runner) -> None:
        self._service = service
        self._layout = layout
        self._runner = runner
        self._path: Path | None = None
        self._field: ReadField | None = None
        self._asked: _AskedKey | None = None
        self._current: PagePreview | None = None
        self._generation = 0
        self._busy = False
        self._preparing = False
        self._error: str | None = None
        self._view_width: Callable[[], int] = lambda: PREVIEW_WIDTH_PX
        self._changed: Observable[None] = Observable()

    # --- state -----------------------------------------------------------------------------
    @property
    def path(self) -> Path | None:
        """The file whose page is asked for, or ``None`` after :meth:`clear`."""
        return self._path

    @property
    def field(self) -> ReadField | None:
        """The read field whose page is asked for, or ``None`` after :meth:`clear`."""
        return self._field

    @property
    def current(self) -> PagePreview | None:
        """The loaded page, or ``None`` while loading, after an error, or with nothing asked."""
        return self._current

    @property
    def busy(self) -> bool:
        """True while the page is being loaded."""
        return self._busy

    @property
    def preparing(self) -> bool:
        """True while Word makes the original-layout PDF of the file (a cache miss)."""
        return self._preparing

    @property
    def error(self) -> str | None:
        """Catalog key of the last failure, or ``None``."""
        return self._error

    @property
    def unmarked(self) -> bool:
        """True when a page is shown and no passage is marked on it."""
        return self._current is not None and self._current.match_count == 0

    @property
    def shown_page(self) -> int | None:
        """The page number to show: the layout page of a Word file, else the field's page."""
        if self._current is not None and self._current.layout_page is not None:
            return self._current.layout_page
        return None if self._field is None else self._field.page

    @property
    def shown_pages(self) -> int | None:
        """The page count of the Word layout the page is in, or ``None`` for a PDF or no page."""
        if self._current is None:
            return None
        return self._current.layout_page_count

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every change of state; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def use_view_width(self, source: Callable[[], int]) -> None:
        """Render the page as wide as ``source`` says the view is, in screen pixels."""
        self._view_width = source

    # --- user actions ----------------------------------------------------------------------
    def show(self, path: Path, field: ReadField) -> None:
        """Load the page of ``field`` in the file at ``path``, unless it was asked for already."""
        width = render_width(self._view_width())
        key: _AskedKey = (path, field, width)
        if key == self._asked:
            return
        self._asked = key
        self._path = path
        self._field = field
        self._current = None
        self._request(path, field, width)

    def clear(self) -> None:
        """Drop the page and any load in progress; the next :meth:`show` loads again."""
        self._generation += 1
        self._asked = None
        self._path = None
        self._field = None
        self._current = None
        self._busy = False
        self._preparing = False
        self._error = None
        self._changed.notify(None)

    # --- loading ---------------------------------------------------------------------------
    def _request(self, path: Path, field: ReadField, width: int) -> None:
        self._generation += 1
        generation = self._generation
        self._busy = True
        self._preparing = self._layout.needs_layout(path)
        self._error = None
        self._changed.notify(None)
        self._runner(
            lambda: self._load(path, field, width),
            lambda loaded: self._done(generation, loaded),
        )

    def _load(self, path: Path, field: ReadField, width: int) -> _Loaded:
        """Runs on the worker thread; touches no view state."""
        try:
            preview = self._service.show(path, field, width_px=width)
        except PreviewMissingError:
            return _Loaded(preview=None, error=ERROR_MISSING)
        except DocSearchError:
            return _Loaded(preview=None, error=ERROR_PREVIEW)
        return _Loaded(preview=preview)

    def _done(self, generation: int, loaded: _Loaded) -> None:
        if generation != self._generation:
            return
        self._busy = False
        self._preparing = False
        self._current = loaded.preview
        self._error = None if loaded.preview is not None else loaded.error
        self._changed.notify(None)
