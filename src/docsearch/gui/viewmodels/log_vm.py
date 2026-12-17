"""The Log tab's view model (M13-T21): days, filters, rows, one selected entry, Follow. No Qt.

Reads go through the injected ``LogSource`` (``LogService`` fits it) and the runner, so the work
can run off the UI thread. A read that finishes after a newer one has started is dropped.
Follow asks for new lines only through :meth:`LogViewModel.tick`, which the view calls on a timer
every ``FOLLOW_INTERVAL_MS``; it reads only while the tab is visible, Follow is on and the
shown day is today. Failures never reach the view as exceptions: ``error`` and ``notice`` hold
catalog keys. Log messages are never written to a log by this module.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final

from docsearch.common.observable import Observable
from docsearch.domain.log_entry import LogEntry, LogTail
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.log_folder import LogFolderOpener
from docsearch.gui.viewmodels.log_ports import LogFileOpener, LogSource
from docsearch.gui.viewmodels.log_rows import LogDetail, LogRow, detail_of, entry_text, row_of
from docsearch.services.log_parse import LevelFilter

__all__ = ["LogDetail", "LogRow", "LogSource", "LogViewModel", "entry_text"]

ROW_CAP: Final = 5000
TAIL_LIMIT: Final = 500
FOLLOW_INTERVAL_MS: Final = 2000
LEVELS: Final[tuple[LevelFilter, ...]] = ("all", "warning", "error")
LEVEL_KEYS: Final[dict[str, str]] = {
    "all": "log.level_all",
    "warning": "log.level_warning",
    "error": "log.level_error",
}
TODAY_KEY: Final = "log.today"
ERROR_READ: Final[str] = "log.read_failed"
NOTICE_COPIED: Final = "log.copied"
ERROR_OPEN_FOLDER: Final = "log.open_folder_failed"


@dataclass(frozen=True, slots=True)
class _Page:
    """What one refresh reads: the days with a file and the newest entries of the shown day."""

    days: tuple[date, ...]
    tail: LogTail


def _with_today(days: tuple[date, ...], today: date) -> tuple[date, ...]:
    """The days with a file plus today (offered even without a file), newest first."""
    return tuple(sorted(set(days) | {today}, reverse=True))


class LogViewModel:
    """The Log tab: the day's entries, filters, Follow, one selected entry, copy."""

    def __init__(
        self,
        service: LogSource,
        catalog: Catalog,
        runner: Runner = run_now,
        *,
        today: Callable[[], date] = date.today,
        row_cap: int = ROW_CAP,
        tail_limit: int = TAIL_LIMIT,
        opener: LogFileOpener | None = None,
        folder: Path | None = None,
    ) -> None:
        self._service = service
        self._catalog = catalog
        self._runner = runner
        self._today = today
        self._cap = row_cap
        self._tail_limit = tail_limit
        self._folder_opener = LogFolderOpener(opener, folder)
        self._day: date = today()
        self._days: tuple[date, ...] = (self._day,)
        self._level: LevelFilter = "all"
        self._contains: str | None = None
        self._follow = False
        self._entries: list[LogEntry] = []
        self._offset = 0
        self._loaded = False
        self._picked: LogEntry | None = None
        self._generation = 0
        self._tick_busy = False
        self._error: str | None = None
        self._notice: str | None = None
        self._notice_count = 0
        self._changed: Observable[None] = Observable()

    # Properties

    @property
    def days(self) -> tuple[date, ...]:
        """Days offered in the day list, newest first; today is always in it."""
        return self._days

    @property
    def day(self) -> date:
        """The day shown."""
        return self._day

    @property
    def level(self) -> LevelFilter:
        """The level filter: ``all``, ``warning`` (warnings and errors) or ``error``."""
        return self._level

    @property
    def contains(self) -> str | None:
        """The text the message must contain, or None."""
        return self._contains

    @property
    def follow(self) -> bool:
        """Whether new entries are read while the tab is visible."""
        return self._follow

    @property
    def rows(self) -> tuple[LogRow, ...]:
        """The shown entries, oldest first."""
        return tuple(row_of(index, entry) for index, entry in enumerate(self._entries))

    @property
    def selected(self) -> LogDetail | None:
        """The selected entry in full, or None."""
        return None if self._picked is None else detail_of(self._picked)

    @property
    def error(self) -> str | None:
        """Catalog key of the last failure, or None."""
        return self._error

    @property
    def notice(self) -> str | None:
        """Catalog key of the last success message, or None."""
        return self._notice

    @property
    def notice_count(self) -> int:
        """The ``{count}`` of :attr:`notice`."""
        return self._notice_count

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after any of the properties changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def level_options(self) -> tuple[tuple[LevelFilter, str], ...]:
        """``(level, label)`` for the level filter, labels from the catalog."""
        return tuple((level, self._catalog.t(LEVEL_KEYS[level])) for level in LEVELS)

    def day_label(self, day: date) -> str:
        """Text of a day in the day list: "Today" for today, otherwise the ISO date."""
        if day == self._today():
            return self._catalog.t(TODAY_KEY)
        return day.isoformat()

    # Actions

    def refresh(self) -> None:
        """Read the days and the newest entries of the shown day through the runner."""
        self._generation += 1
        generation = self._generation
        day, level, contains = self._day, self._level, self._contains
        self._runner(
            lambda: guarded(lambda: self._read_page(day, level, contains)),
            lambda page: self._apply_page(generation, page),
        )

    def set_day(self, day: date) -> None:
        """Show another day: the rows and the offset are reset, then the day is read."""
        self._day = day
        self._reset()

    def set_level(self, level: LevelFilter) -> None:
        """Filter by level; the rows are read again."""
        if level not in LEVELS:
            raise ValueError(f"unknown log level filter {level!r}")
        self._level = level
        self._reset()

    def set_contains(self, text: str) -> None:
        """Keep only entries whose message contains ``text`` (blank means no filter)."""
        self._contains = text.strip() or None
        self._reset()

    def set_follow(self, on: bool) -> None:
        """Turn Follow on or off. Turning it on does not read; the next tick does."""
        self._follow = on
        self._publish()

    def select(self, row: int | None) -> None:
        """Select the row at ``row`` (its ``entry`` index); None or an unknown row clears it."""
        if row is None or not 0 <= row < len(self._entries):
            self._picked = None
        else:
            self._picked = self._entries[row]
        self._publish()

    def copy_text(self) -> str:
        """The selected entry as text, or every shown entry when none is selected."""
        targets = (self._picked,) if self._picked is not None else tuple(self._entries)
        self._notice = NOTICE_COPIED
        self._notice_count = len(targets)
        self._publish()
        return "\n".join(entry_text(entry) for entry in targets)

    def open_log_folder(self) -> None:
        """Select the log file of the shown day (or the newest day's) in Explorer.

        Without a file, or without an opener, :attr:`error` becomes ``log.open_folder_failed``.
        """
        if not self._folder_opener.open_newest(self._day, self._days):
            self._error = ERROR_OPEN_FOLDER
            self._publish()

    def tick(self, *, visible: bool) -> None:
        """Called on each Follow interval by the view: read new lines only when they are shown."""
        if not self._may_follow(visible):
            return
        self._tick_busy = True
        generation = self._generation
        day, level, contains, offset = self._day, self._level, self._contains, self._offset
        self._runner(
            lambda: guarded(lambda: self._service.since(day, offset, level, contains)),
            lambda tail: self._apply_tail(generation, tail),
        )

    # Reads and results

    def _may_follow(self, visible: bool) -> bool:
        return (
            self._follow
            and visible
            and self._loaded
            and not self._tick_busy
            and self._day == self._today()
        )

    def _read_page(self, day: date, level: LevelFilter, contains: str | None) -> _Page:
        days = self._service.days()
        tail = self._service.tail(day, self._tail_limit, level, contains)
        return _Page(days=days, tail=tail)

    def _apply_page(self, generation: int, page: _Page | None) -> None:
        if generation != self._generation:
            return
        if page is None:
            self._error = ERROR_READ
        else:
            self._days = _with_today(page.days, self._today())
            self._entries = list(page.tail.entries)
            self._offset = page.tail.end_offset
            self._loaded = True
            self._error = None
            self._keep_picked()
        self._publish()

    def _apply_tail(self, generation: int, tail: LogTail | None) -> None:
        self._tick_busy = False
        if generation != self._generation:
            return
        if tail is None:
            self._error = ERROR_READ
        else:
            self._error = None
            self._append(tail)
        self._publish()

    def _append(self, tail: LogTail) -> None:
        """Add new entries. A file that got smaller was replaced, so its lines start the list."""
        if tail.end_offset < self._offset:
            self._entries = []
        self._entries.extend(tail.entries)
        self._offset = tail.end_offset
        if len(self._entries) > self._cap:
            self._entries = self._entries[-self._cap :]
        self._keep_picked()

    def _keep_picked(self) -> None:
        """Clear the selection when its entry is no longer shown."""
        if self._picked is not None and self._picked not in self._entries:
            self._picked = None

    def _reset(self) -> None:
        """A day or filter changed: forget the shown rows and read again."""
        self._entries = []
        self._offset = 0
        self._loaded = False
        self._picked = None
        self._publish()
        self.refresh()

    def _publish(self) -> None:
        self._changed.notify(None)
