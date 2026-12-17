"""The "Save logs for support" dialog's view model (M13-T23). No Qt.

The dialog shows the warning, the day choices (1, 7 or 30 days), and offers the proposed file
name ``docsearch-logs-YYYY-MM-DD.zip``. :meth:`LogBundleViewModel.save` writes the zip through the
injected service and the runner. The chooser of the dialog asks before a file is replaced, so the
save always passes ``overwrite``. Failures never reach the view as exceptions: :attr:`state` says
what happened and :meth:`message` gives the catalog text. Nothing is sent anywhere.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final, Protocol

from docsearch.common.observable import Observable
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, run_now
from docsearch.services.log_bundle import (
    REASON_NO_LOGS,
    BundleResult,
    LogBundleError,
)

DAY_CHOICES: Final[tuple[int, ...]] = (1, 7, 30)
DEFAULT_DAYS: Final = 7
NAME_TEMPLATE: Final = "docsearch-logs-{day}.zip"
DAY_KEYS: Final[dict[int, str]] = {
    1: "log.save_days_1",
    7: "log.save_days_7",
    30: "log.save_days_30",
}
KEY_TITLE: Final = "log.save_title"
KEY_WARNING: Final = "log.save_warning"
KEY_FILTER: Final = "log.save_filter"
KEY_DONE: Final = "log.save_done"
KEY_EMPTY: Final = "log.save_empty"
KEY_FAILED: Final = "log.save_failed"


class BundleState(StrEnum):
    """What the last save did. ``IDLE`` until the first save ends."""

    IDLE = "idle"
    SAVED = "saved"
    EMPTY = "empty"
    FAILED = "failed"


class BundleSource(Protocol):
    """The part of ``LogBundleService`` the view model uses."""

    def save(
        self, target: Path, days: int = DEFAULT_DAYS, *, overwrite: bool = False
    ) -> BundleResult:
        """Write the zip; raises ``LogBundleError`` with a reason code."""
        ...


def _state_of(error: LogBundleError) -> BundleState:
    return BundleState.EMPTY if error.reason == REASON_NO_LOGS else BundleState.FAILED


class LogBundleViewModel:
    """The save dialog: the days, the proposed name, one save at a time, the outcome."""

    def __init__(
        self,
        service: BundleSource,
        catalog: Catalog,
        runner: Runner = run_now,
        *,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._service = service
        self._catalog = catalog
        self._runner = runner
        self._today = today
        self._days = DEFAULT_DAYS
        self._busy = False
        self._state = BundleState.IDLE
        self._saved: Path | None = None
        self._changed: Observable[None] = Observable()

    @property
    def days(self) -> int:
        """The number of days to save: 1, 7 or 30."""
        return self._days

    @property
    def busy(self) -> bool:
        """True while a save runs; the Save button is disabled meanwhile."""
        return self._busy

    @property
    def state(self) -> BundleState:
        """The outcome of the last save."""
        return self._state

    @property
    def saved_path(self) -> Path | None:
        """Where the last successful save went, or None."""
        return self._saved

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after a property changed; returns an unsubscribe function."""
        return self._changed.subscribe(lambda _none: callback())

    def title(self) -> str:
        """The dialog title."""
        return self._catalog.t(KEY_TITLE)

    def warning(self) -> str:
        """The warning shown before the chooser opens: the logs hold names of files and folders."""
        return self._catalog.t(KEY_WARNING)

    def file_filter(self) -> str:
        """The file-type filter of the chooser."""
        return self._catalog.t(KEY_FILTER)

    def day_options(self) -> tuple[tuple[int, str], ...]:
        """``(days, label)`` for the day choices, labels from the catalog."""
        return tuple((days, self._catalog.t(DAY_KEYS[days])) for days in DAY_CHOICES)

    def proposed_name(self) -> str:
        """The file name the chooser starts with, for example ``docsearch-logs-2026-12-18.zip``."""
        return NAME_TEMPLATE.format(day=self._today().isoformat())

    def set_days(self, days: int) -> None:
        """Choose how many days to save; only the choices are accepted."""
        if days not in DAY_CHOICES:
            raise ValueError(f"unknown log period {days!r}")
        self._days = days
        self._publish()

    def message(self) -> str | None:
        """The result line in the catalog language, or None before the first save."""
        if self._state is BundleState.SAVED and self._saved is not None:
            return self._catalog.t(KEY_DONE, path=str(self._saved))
        keys = {BundleState.EMPTY: KEY_EMPTY, BundleState.FAILED: KEY_FAILED}
        key = keys.get(self._state)
        return None if key is None else self._catalog.t(key)

    def save(self, target: Path) -> None:
        """Save the chosen days to ``target`` through the runner; ignored while one is running."""
        if self._busy:
            return
        self._busy = True
        self._publish()
        days = self._days
        self._runner(lambda: self._attempt(target, days), self._apply)

    def _attempt(self, target: Path, days: int) -> BundleResult | LogBundleError:
        """The save itself, run by the runner. Errors come back as values, not raised."""
        try:
            return self._service.save(target, days, overwrite=True)
        except LogBundleError as exc:
            return exc

    def _apply(self, outcome: BundleResult | LogBundleError) -> None:
        self._busy = False
        if isinstance(outcome, LogBundleError):
            self._state = _state_of(outcome)
            self._saved = None
        else:
            self._state = BundleState.SAVED
            self._saved = outcome.path
        self._publish()

    def _publish(self) -> None:
        self._changed.notify(None)
