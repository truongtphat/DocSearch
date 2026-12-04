"""The morning summary banner's view model (M5-T09). No Qt.

``load`` reads the summary since the last dismissal once when the main window opens, through the
runner (a worker thread in the app). ``dismiss`` hides it and stores the time, so the banner is
shown once per dismissal. Every visible text comes from the catalog.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from docsearch.common.observable import Observable
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.services.summary import MorningSummary


class SummarySource(Protocol):
    """The part of ``MorningSummaryService`` the banner uses."""

    def pending(self) -> MorningSummary | None:
        """The summary since the last dismissal, or ``None``."""
        ...

    def mark_seen(self) -> None:
        """Remember that the summary was dismissed now."""
        ...


def summary_text(summary: MorningSummary, catalog: Catalog) -> str:
    """The banner sentence, for example "Last night: 25 new files, 3 updated, ..."."""
    return catalog.t(
        "summary.banner",
        new=f"{summary.new:,}",
        changed=f"{summary.changed:,}",
        deleted=f"{summary.deleted:,}",
        failed=f"{summary.failed:,}",
    )


class SummaryViewModel:
    """Holds the summary to show, if any, and dismisses it."""

    def __init__(self, service: SummarySource, runner: Runner = run_now) -> None:
        self._service = service
        self._runner = runner
        self._summary: MorningSummary | None = None
        self._changed: Observable[None] = Observable()

    @property
    def summary(self) -> MorningSummary | None:
        """The summary to show now; ``None`` when there is none or it was dismissed."""
        return self._summary

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` when the summary to show changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def load(self) -> None:
        """Read the summary since the last dismissal, off the UI thread."""
        self._runner(lambda: guarded(self._service.pending), self._apply)

    def dismiss(self) -> None:
        """Hide the banner and remember that the summary was seen."""
        self._apply(None)
        self._runner(lambda: guarded(self._service.mark_seen), _ignore)

    def _apply(self, summary: MorningSummary | None) -> None:
        self._summary = summary
        self._changed.notify(None)


def _ignore(_result: object) -> None:
    """Result of a write that nothing waits for."""
