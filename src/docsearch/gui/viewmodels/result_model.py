"""Lazy paging of search results for the result list (M5-T03, generic since M8-T12). No Qt here.

``ResultModel[T]`` pages hits (``SearchHit``) or file groups (``FileGroup``) with the same code.
The list knows the total number of items from the first page. A row whose page is not loaded
returns ``None`` from :meth:`ResultModel.hit_at` and asks for the page once through the
``request`` callback. The callback runs the search off the UI thread and hands the page back
with :meth:`ResultModel.supply`. A page that belongs to a superseded search is ignored, because
:meth:`ResultModel.reset` starts a new generation. At most ``MAX_CACHED_PAGES`` pages are kept.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from docsearch.common.observable import Observable

PAGE_SIZE = 100
MAX_CACHED_PAGES = 20

PageRequest = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class ResultChange:
    """What changed: the whole list (``reset``) or the rows of one loaded page."""

    reset: bool
    rows: range


class ResultModel[T]:
    """Total item count, loaded pages and the requests still to send."""

    def __init__(self, request: PageRequest, page_size: int = PAGE_SIZE) -> None:
        if page_size < 1:
            raise ValueError("page size must be at least 1")
        self._request = request
        self._page_size = page_size
        self._total = 0
        self._generation = 0
        self._pages: OrderedDict[int, tuple[T, ...]] = OrderedDict()
        self._requested: set[int] = set()
        self._changed: Observable[ResultChange] = Observable()

    @property
    def total(self) -> int:
        """Number of hits of the current search, over all pages."""
        return self._total

    @property
    def page_size(self) -> int:
        """Hits per page; the search must ask for pages of this size."""
        return self._page_size

    @property
    def generation(self) -> int:
        """Changes on every :meth:`reset`. Pages carry the generation they were asked for."""
        return self._generation

    def subscribe(self, callback: Callable[[ResultChange], None]) -> Callable[[], None]:
        """Call ``callback`` when the list is reset or a page arrives; returns an unsubscribe."""
        return self._changed.subscribe(callback)

    def reset(self, total: int) -> int:
        """Start a new list of ``total`` hits; drops every loaded page. Returns the generation."""
        if total < 0:
            raise ValueError("total must not be negative")
        self._generation += 1
        self._total = total
        self._pages.clear()
        self._requested.clear()
        self._changed.notify(ResultChange(reset=True, rows=range(total)))
        return self._generation

    def row_count(self) -> int:
        """Rows in the list. Asking for it never loads a page."""
        return self._total

    def hit_at(self, row: int) -> T | None:
        """The item on ``row``, or ``None`` when its page is not loaded (the page is requested)."""
        if not 0 <= row < self._total:
            return None
        index_page, offset = divmod(row, self._page_size)
        page = index_page + 1  # page numbers start at 1
        hits = self._pages.get(page)
        if hits is None:
            self._ask(page)
            return None
        self._pages.move_to_end(page)
        return hits[offset] if offset < len(hits) else None

    def supply(self, generation: int, page: int, hits: Sequence[T]) -> bool:
        """Store a loaded page. Returns False (and stores nothing) for a superseded generation."""
        if generation != self._generation:
            return False
        self._requested.discard(page)
        self._pages[page] = tuple(hits)
        self._pages.move_to_end(page)
        while len(self._pages) > MAX_CACHED_PAGES:
            self._pages.popitem(last=False)
        first = (page - 1) * self._page_size
        rows = range(first, min(first + len(hits), self._total))
        self._changed.notify(ResultChange(reset=False, rows=rows))
        return True

    def release(self, generation: int, page: int) -> None:
        """Forget a request that failed, so the page is asked for again when it is shown."""
        if generation == self._generation:
            self._requested.discard(page)

    def loaded_pages(self) -> tuple[int, ...]:
        """Page numbers currently held, for tests and the status line."""
        return tuple(self._pages)

    def _ask(self, page: int) -> None:
        if page in self._requested:
            return
        self._requested.add(page)
        self._request(self._generation, page)
