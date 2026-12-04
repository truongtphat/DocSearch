"""The problem list's view model (M5-T07): one page of failed files, Retry, no Qt.

Only the current page is ever held (``PAGE_SIZE`` rows). Each read and each Retry runs through
the runner. A read that finishes after a newer one has started is dropped.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from docsearch.common.observable import Observable
from docsearch.domain.status import Problem
from docsearch.gui.viewmodels.background import Runner, guarded, run_now

PAGE_SIZE = 50


class ProblemSource(Protocol):
    """The part of ``StatusService`` the problem list uses."""

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        """One page of failed paths."""
        ...

    def problem_count(self) -> int:
        """How many failed paths there are."""
        ...

    def retry(self, file_id: int) -> None:
        """Re-queue one failed file."""
        ...

    def retry_all(self) -> int:
        """Re-queue every failed file; return how many."""
        ...


@dataclass(frozen=True, slots=True)
class ProblemPage:
    """One page read from the index.

    Attributes:
        rows: The problems on this page (at most the page size).
        total: All failed paths.
        page: Zero-based number of this page (clamped to the pages that exist).
        page_count: Pages that exist; at least 1, so an empty list shows "page 1 of 1".
    """

    rows: tuple[Problem, ...]
    total: int
    page: int
    page_count: int


class ProblemsViewModel:
    """Shows one page of problems and re-queues files on request."""

    def __init__(
        self,
        service: ProblemSource,
        runner: Runner = run_now,
        page_size: int = PAGE_SIZE,
    ) -> None:
        self._service = service
        self._runner = runner
        self._size = page_size
        self._generation = 0
        self._current = ProblemPage(rows=(), total=0, page=0, page_count=1)
        self._changed: Observable[None] = Observable()

    @property
    def current(self) -> ProblemPage:
        """The page read by the last refresh."""
        return self._current

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after the page changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def refresh(self) -> None:
        """Read the current page again (after a change, or when the list is shown)."""
        self._load(self._current.page)

    def next_page(self) -> None:
        """Show the next page when there is one."""
        if self._current.page + 1 < self._current.page_count:
            self._load(self._current.page + 1)

    def previous_page(self) -> None:
        """Show the previous page when there is one."""
        if self._current.page > 0:
            self._load(self._current.page - 1)

    def retry(self, file_id: int) -> None:
        """Re-queue one file, then show the page again."""
        self._runner(lambda: guarded(lambda: self._service.retry(file_id)), self._after_change)

    def retry_all(self) -> None:
        """Re-queue every file that has an index row, then show the page again."""
        self._runner(lambda: guarded(self._service.retry_all), self._after_change)

    def _load(self, page: int) -> None:
        self._generation += 1
        generation = self._generation
        self._runner(
            lambda: guarded(lambda: self._fetch(page)),
            lambda result: self._apply(generation, result),
        )

    def _fetch(self, page: int) -> ProblemPage:
        total = self._service.problem_count()
        page_count = max(1, math.ceil(total / self._size))
        number = min(page, page_count - 1)
        rows = self._service.problems(self._size, number * self._size)
        return ProblemPage(rows=rows, total=total, page=number, page_count=page_count)

    def _apply(self, generation: int, result: ProblemPage | None) -> None:
        if generation != self._generation or result is None:
            return
        self._current = result
        self._changed.notify(None)

    def _after_change(self, _result: object) -> None:
        self.refresh()
