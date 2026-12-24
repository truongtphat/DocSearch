"""View model of the page preview (M5-T04). No Qt: the preview widget draws its state.

``show(hit, query)`` loads the unit of a search hit, and the list of units of its file that match
the query. Loads run through the injected ``runner`` (on the thread pool in the app, synchronously
in tests). Every load gets a generation number; a result that arrives after a newer load started
is dropped. Next and previous move first through the matches inside the unit, then to the next
(or previous) unit that has a match; the list wraps around. A unit without a match on the page
(for example a scanned page whose OCR found nothing) is skipped while moving. Errors become
catalog keys (``error``); the preview never raises into the UI.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.models import SearchHit
from docsearch.gui.viewmodels.search_vm import Runner
from docsearch.services.preview import PagePreview, PreviewMissingError

ERROR_PREVIEW = "error.preview"
ERROR_MISSING = "error.preview_missing"
PREVIEW_WIDTH_PX = 900  # the least width a page is rendered at
PREVIEW_MAX_WIDTH_PX = 2400  # a 4K screen at 200 %; a scan takes about a second at this width


class PreviewBackend(Protocol):
    """The part of ``PreviewService`` the view model uses."""

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = ...
    ) -> PagePreview:
        """One unit with its matches; raises ``DocSearchError`` subclasses."""
        ...

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        """Unit numbers of the file with a match, ascending."""
        ...

    def needs_layout(self, file_path: Path) -> bool:
        """True when a Word file must first be laid out by Word (no cached PDF yet)."""
        ...


@dataclass(frozen=True, slots=True)
class _Plan:
    """How a load was asked for: where the highlight lands, which way to move, how far to skip."""

    landing: str
    direction: int
    budget: int


@dataclass(frozen=True, slots=True)
class _Loaded:
    """The result of one load. ``matches`` is only set by :meth:`PreviewViewModel.show`."""

    preview: PagePreview | None
    matches: tuple[int, ...] | None = None
    error: str | None = None


_FIRST = "first"
_LAST = "last"


class PreviewViewModel:
    """The unit being previewed, its highlights and its position among the matching units."""

    def __init__(self, *, service: PreviewBackend, runner: Runner) -> None:
        self._service = service
        self._runner = runner
        self._file: Path | None = None
        self._unit: int | None = None
        self._hit: SearchHit | None = None
        self._query = ""
        self._units: tuple[int, ...] = ()
        self._unit_index = 0
        self._current: PagePreview | None = None
        self._highlight = 0
        self._generation = 0
        self._busy = False
        self._preparing = False
        self._error: str | None = None
        self._view_width: Callable[[], int] = lambda: PREVIEW_WIDTH_PX
        self._changed: Observable[None] = Observable()

    # --- state -----------------------------------------------------------------------------
    @property
    def file(self) -> Path | None:
        """The file being previewed, or ``None`` before the first :meth:`show`."""
        return self._file

    @property
    def unit(self) -> int | None:
        """The unit being shown or loaded, or ``None`` before the first :meth:`show` (M14-T10)."""
        return self._unit

    @property
    def hit(self) -> SearchHit | None:
        """The hit last passed to :meth:`show`, or ``None`` before the first show (M14-T11)."""
        return self._hit

    @property
    def current(self) -> PagePreview | None:
        """The loaded unit, or ``None`` while loading or after an error."""
        return self._current

    @property
    def position(self) -> tuple[int, int]:
        """``(index, count)`` of the unit among the units of the file that match; ``(0, 0)``."""
        if self._current is None or not self._units:
            return (0, 0)
        return (self._unit_index + 1, len(self._units))

    @property
    def highlight(self) -> tuple[int, int]:
        """``(index, count)`` of the match on the unit; ``(0, 0)`` when it has none."""
        if self._current is None or self._current.match_count == 0:
            return (0, 0)
        return (self._highlight + 1, self._current.match_count)

    @property
    def highlight_index(self) -> int:
        """0-based index of the match shown on the unit."""
        return self._highlight

    @property
    def busy(self) -> bool:
        """True while a unit is being loaded."""
        return self._busy

    @property
    def preparing(self) -> bool:
        """True while Word makes the original-layout PDF of a Word file (a cache miss)."""
        return self._preparing

    @property
    def error(self) -> str | None:
        """Catalog key of the last error, or ``None``."""
        return self._error

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every change of state; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def use_view_width(self, source: Callable[[], int]) -> None:
        """Render each page as wide as ``source`` says the view is, in screen pixels."""
        self._view_width = source

    # --- user actions ----------------------------------------------------------------------
    def show(self, hit: SearchHit, query: str) -> None:
        """Preview the unit of ``hit``, with the matches of ``query`` in its file."""
        self._hit = hit
        self._file = hit.file_path
        self._query = query
        self._units = ()
        self._unit_index = 0
        self._current = None
        self._request(hit.file_path, hit.unit_number, _Plan(_FIRST, 0, 0), with_matches=True)

    def next_match(self) -> None:
        """Move to the next match on the unit, else to the next matching unit (wraps around)."""
        if not self._can_move():
            return
        if self._highlight + 1 < self._count():
            self._highlight += 1
            self._changed.notify(None)
            return
        if len(self._units) <= 1:
            self._highlight = 0
            self._changed.notify(None)
            return
        self._step(1, len(self._units) - 1)

    def previous_match(self) -> None:
        """Move to the previous match on the unit, else to the previous matching unit."""
        if not self._can_move():
            return
        if self._highlight > 0:
            self._highlight -= 1
            self._changed.notify(None)
            return
        if len(self._units) <= 1:
            self._highlight = max(0, self._count() - 1)
            self._changed.notify(None)
            return
        self._step(-1, len(self._units) - 1)

    def next_page(self) -> None:
        """Move to the next matching unit of the file (wraps around); no-op with one unit."""
        self._move_page(1)

    def previous_page(self) -> None:
        """Move to the previous matching unit of the file (wraps around); no-op with one unit."""
        self._move_page(-1)

    # --- loading ---------------------------------------------------------------------------
    def _move_page(self, direction: int) -> None:
        if not self._can_move() or len(self._units) <= 1:
            return
        self._step(direction, 0)

    def _can_move(self) -> bool:
        return self._current is not None and not self._busy and self._file is not None

    def _count(self) -> int:
        return 0 if self._current is None else self._current.match_count

    def _step(self, direction: int, budget: int) -> None:
        """Load the unit before or after the current one (wrapping), in ``direction``."""
        if self._file is None or not self._units:
            return
        target = self._units[(self._unit_index + direction) % len(self._units)]
        landing = _FIRST if direction > 0 else _LAST
        self._request(self._file, target, _Plan(landing, direction, budget), with_matches=False)

    def _request(self, path: Path, unit: int, plan: _Plan, *, with_matches: bool) -> None:
        self._generation += 1
        generation = self._generation
        self._unit = unit
        words = _words(self._query)
        width = render_width(self._view_width())
        self._busy = True
        self._preparing = self._service.needs_layout(path)
        self._error = None
        self._changed.notify(None)
        self._runner(
            lambda: self._load(path, unit, words, width, with_matches),
            lambda loaded: self._done(generation, unit, plan, loaded),
        )

    def _load(
        self, path: Path, unit: int, words: Sequence[str], width: int, with_matches: bool
    ) -> _Loaded:
        """Runs on the worker thread; touches no view state."""
        try:
            matches = _matches(self._service, path, words, with_matches)
            preview = self._service.preview(path, unit, words, width_px=width)
        except PreviewMissingError:
            return _Loaded(preview=None, error=ERROR_MISSING)
        except DocSearchError:
            return _Loaded(preview=None, error=ERROR_PREVIEW)
        return _Loaded(preview=preview, matches=matches)

    def _done(self, generation: int, unit: int, plan: _Plan, loaded: _Loaded) -> None:
        if generation != self._generation:
            return
        self._busy = False
        self._preparing = False
        if loaded.error is not None or loaded.preview is None:
            self._current = None
            self._error = loaded.error
            self._changed.notify(None)
            return
        if loaded.matches is not None:
            self._units = _with_unit(loaded.matches, unit)
        self._unit_index = self._units.index(unit)
        self._current = loaded.preview
        if loaded.preview.match_count == 0 and plan.direction != 0 and plan.budget > 0:
            self._step(plan.direction, plan.budget - 1)
            return
        self._highlight = _landing_index(plan.landing, loaded.preview.match_count)
        self._changed.notify(None)


def render_width(view: int) -> int:
    """The width to render a page at, shared by the preview and the passage pane (M15-T26): the
    view's own width, twice that for a narrow one, so a zoomed page stays readable."""
    width = 2 * view if view < PREVIEW_WIDTH_PX else view
    return min(max(width, PREVIEW_WIDTH_PX), PREVIEW_MAX_WIDTH_PX)


def _words(query: str) -> tuple[str, ...]:
    """The words to find on the page: none for a blank query, as of a browsed file (M11-T13)."""
    return (query,) if query.strip() else ()


def _matches(
    service: PreviewBackend, path: Path, words: Sequence[str], with_matches: bool
) -> tuple[int, ...] | None:
    """The matching units of the file; no lookup without words (the shown unit only)."""
    if not with_matches:
        return None
    if not words:
        return ()
    return service.matches_in_file(path, words)


def _with_unit(matches: tuple[int, ...], unit: int) -> tuple[int, ...]:
    """The matching units, with the shown unit added in order when it is not in the list."""
    return tuple(sorted(set(matches) | {unit}))


def _landing_index(landing: str, count: int) -> int:
    if count == 0:
        return 0
    return 0 if landing == _FIRST else count - 1
