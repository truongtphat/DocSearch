"""The Log tab's view model (M13-T21): filters, days, Follow, row cap, selection, copy. No Qt.

The service is a fake that keeps each day's entries in a list; an offset is a count of entries.
The English catalog is the real ``en.toml``. Messages and paths are fictional.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import cast

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.domain.log_entry import LogEntry, LogTail
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.log_vm import ERROR_READ, LogViewModel
from docsearch.services.log_parse import LevelFilter
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner

TODAY = date(2026, 12, 18)
YESTERDAY = date(2026, 12, 17)
RANK = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
MIN_RANK = {"all": 0, "warning": 30, "error": 40}
Query = tuple[date, int, str, str | None]


def entry(
    minute: int,
    message: str = "Indexed folder",
    *,
    level: str = "INFO",
    extra: tuple[str, ...] = (),
) -> LogEntry:
    return LogEntry(
        time=datetime(2026, 12, 18, 9, minute, 0),
        pid=7,
        program="desktop app",
        level=level,
        logger="docsearch.start",
        message=message,
        extra=extra,
    )


def kept(entries: Sequence[LogEntry], min_level: str, contains: str | None) -> list[LogEntry]:
    return [
        item
        for item in entries
        if RANK[item.level] >= MIN_RANK[min_level]
        and (contains is None or contains in item.message)
    ]


class FakeLogSource:
    """Serves the entries of each day; records every call. ``error`` makes every read fail."""

    def __init__(self, files: dict[date, list[LogEntry]] | None = None) -> None:
        self.files: dict[date, list[LogEntry]] = {
            day: list(items) for day, items in (files or {}).items()
        }
        self.error: Exception | None = None
        self.tail_calls: list[Query] = []
        self.since_calls: list[Query] = []

    def _check(self) -> None:
        if self.error is not None:
            raise self.error

    def days(self) -> tuple[date, ...]:
        self._check()
        return tuple(sorted(self.files, reverse=True))

    def tail(
        self,
        day: date,
        limit: int = 200,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        self.tail_calls.append((day, limit, min_level, contains))
        self._check()
        raw = self.files.get(day, [])
        matching = kept(raw, min_level, contains)[-limit:]
        return LogTail(entries=tuple(matching), end_offset=len(raw))

    def since(
        self,
        day: date,
        offset: int,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        self.since_calls.append((day, offset, min_level, contains))
        self._check()
        raw = self.files.get(day, [])
        return LogTail(entries=tuple(kept(raw[offset:], min_level, contains)), end_offset=len(raw))

    def append(self, day: date, *items: LogEntry) -> None:
        self.files.setdefault(day, []).extend(items)


def make_vm(
    source: FakeLogSource,
    *,
    runner: Runner = sync_runner,
    row_cap: int = 5000,
) -> LogViewModel:
    return LogViewModel(
        source,
        english_catalog(),
        runner=runner,
        today=lambda: TODAY,
        row_cap=row_cap,
    )


def messages(vm: LogViewModel) -> list[str]:
    return [row.message for row in vm.rows]


def last_query(calls: list[Query]) -> Query:
    return calls[-1]


# Days and reads


def test_today_is_offered_even_without_a_file() -> None:
    vm = make_vm(FakeLogSource())
    assert vm.day == TODAY
    assert vm.days == (TODAY,)
    vm.refresh()
    assert vm.days == (TODAY,)
    assert vm.rows == ()


def test_day_list_is_newest_first_and_includes_today() -> None:
    older = date(2026, 12, 10)
    source = FakeLogSource({older: [entry(1)], YESTERDAY: [entry(2)]})
    vm = make_vm(source)
    vm.refresh()
    assert vm.days == (TODAY, YESTERDAY, older)


def test_refresh_reads_the_newest_entries_of_the_day() -> None:
    source = FakeLogSource({TODAY: [entry(1, "first"), entry(2, "second")]})
    vm = make_vm(source)
    vm.refresh()
    assert last_query(source.tail_calls) == (TODAY, 500, "all", None)
    assert messages(vm) == ["first", "second"]
    rows = vm.rows
    assert [row.time for row in rows] == ["09:01:00", "09:02:00"]
    assert [row.entry for row in rows] == [0, 1]


def test_filters_reach_the_service_with_the_right_arguments() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    vm = make_vm(source)
    vm.set_level("error")
    assert last_query(source.tail_calls) == (TODAY, 500, "error", None)
    vm.set_contains("  invoice  ")
    assert last_query(source.tail_calls) == (TODAY, 500, "error", "invoice")
    assert contains_of(vm) == "invoice"
    vm.set_contains("   ")
    assert last_query(source.tail_calls) == (TODAY, 500, "error", None)
    assert contains_of(vm) is None
    assert level_of(vm) == "error"


def test_level_filter_keeps_only_the_chosen_levels() -> None:
    source = FakeLogSource(
        {
            TODAY: [
                entry(1, "info", level="INFO"),
                entry(2, "warn", level="WARNING"),
                entry(3, "bad", level="ERROR"),
            ]
        }
    )
    vm = make_vm(source)
    vm.set_level("warning")
    assert messages(vm) == ["warn", "bad"]
    vm.set_level("error")
    assert messages(vm) == ["bad"]


def test_unknown_level_filter_is_refused() -> None:
    vm = make_vm(FakeLogSource())
    with pytest.raises(ValueError, match="debug"):
        vm.set_level(cast(LevelFilter, "debug"))
    assert level_of(vm) == "all"


def test_level_options_and_day_labels_come_from_the_catalog() -> None:
    vm = make_vm(FakeLogSource())
    assert vm.level_options() == (
        ("all", "All"),
        ("warning", "Warnings and errors"),
        ("error", "Errors"),
    )
    assert vm.day_label(TODAY) == "Today"
    assert vm.day_label(YESTERDAY) == "2026-12-17"


def test_severity_maps_levels_to_colour_classes() -> None:
    source = FakeLogSource(
        {
            TODAY: [
                entry(1, level="DEBUG"),
                entry(2, level="INFO"),
                entry(3, level="WARNING"),
                entry(4, level="ERROR"),
                entry(5, level="CRITICAL"),
            ]
        }
    )
    vm = make_vm(source)
    vm.refresh()
    assert [row.severity for row in vm.rows] == [
        "normal",
        "normal",
        "warning",
        "error",
        "error",
    ]


def test_read_failure_gives_a_catalog_key_and_keeps_no_exception() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    source.error = DocSearchError("log unreadable")
    vm = make_vm(source)
    vm.refresh()
    assert error_of(vm) == ERROR_READ == "log.read_failed"
    assert vm.rows == ()
    source.error = None
    vm.refresh()
    assert error_of(vm) is None
    assert messages(vm) == ["Indexed folder"]


# Day change and Follow


def test_day_change_resets_rows_offset_and_selection() -> None:
    source = FakeLogSource({TODAY: [entry(1, "a"), entry(2, "b")], YESTERDAY: [entry(3, "y")]})
    vm = make_vm(source)
    vm.refresh()
    vm.select(1)
    vm.set_day(YESTERDAY)
    assert last_query(source.tail_calls)[0] == YESTERDAY
    assert messages(vm) == ["y"]
    assert vm.selected is None
    vm.set_day(TODAY)
    assert messages(vm) == ["a", "b"]
    vm.set_follow(True)
    source.append(TODAY, entry(4, "c"))
    vm.tick(visible=True)
    assert source.since_calls[-1][1] == 2
    assert messages(vm) == ["a", "b", "c"]


def test_follow_off_reads_nothing_on_tick() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    vm = make_vm(source)
    vm.refresh()
    vm.tick(visible=True)
    assert source.since_calls == []


def test_follow_on_but_hidden_reads_nothing() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    vm = make_vm(source)
    vm.refresh()
    vm.set_follow(True)
    vm.tick(visible=False)
    assert source.since_calls == []


def test_follow_needs_a_read_of_the_day_first() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    vm = make_vm(source)
    vm.set_follow(True)
    vm.tick(visible=True)
    assert source.since_calls == []


def test_follow_reads_only_today() -> None:
    source = FakeLogSource({TODAY: [entry(1)], YESTERDAY: [entry(2)]})
    vm = make_vm(source)
    vm.set_day(YESTERDAY)
    vm.set_follow(True)
    vm.tick(visible=True)
    assert source.since_calls == []


def test_visible_tick_appends_new_entries_only_once() -> None:
    source = FakeLogSource({TODAY: [entry(1, "a"), entry(2, "b")]})
    vm = make_vm(source)
    vm.refresh()
    vm.set_follow(True)
    source.append(TODAY, entry(3, "c"))
    vm.tick(visible=True)
    vm.tick(visible=True)
    assert messages(vm) == ["a", "b", "c"]
    assert [call[1] for call in source.since_calls] == [2, 3]


def test_failed_tick_keeps_the_offset_so_nothing_is_lost() -> None:
    source = FakeLogSource({TODAY: [entry(1, "a")]})
    vm = make_vm(source)
    vm.refresh()
    vm.set_follow(True)
    source.append(TODAY, entry(2, "b"))
    source.error = DocSearchError("log unreadable")
    vm.tick(visible=True)
    assert error_of(vm) == ERROR_READ
    assert messages(vm) == ["a"]
    source.error = None
    vm.tick(visible=True)
    assert error_of(vm) is None
    assert messages(vm) == ["a", "b"]
    assert source.since_calls[-1][1] == 1


def test_tick_is_not_doubled_while_a_read_is_running() -> None:
    runner = DeferredRunner()
    source = FakeLogSource({TODAY: [entry(1, "a")]})
    vm = make_vm(source, runner=runner)
    vm.refresh()
    runner.run_at(0)
    vm.set_follow(True)
    source.append(TODAY, entry(2, "b"))
    vm.tick(visible=True)
    vm.tick(visible=True)
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert messages(vm) == ["a", "b"]


# Row cap and selection


def test_row_cap_drops_the_oldest_entries() -> None:
    source = FakeLogSource({TODAY: [entry(1, "e1"), entry(2, "e2")]})
    vm = make_vm(source, row_cap=3)
    vm.refresh()
    vm.set_follow(True)
    source.append(TODAY, entry(3, "e3"), entry(4, "e4"))
    vm.tick(visible=True)
    assert messages(vm) == ["e2", "e3", "e4"]


def test_row_cap_clears_a_selection_that_was_dropped() -> None:
    source = FakeLogSource({TODAY: [entry(1, "e1"), entry(2, "e2")]})
    vm = make_vm(source, row_cap=2)
    vm.refresh()
    vm.select(0)
    vm.set_follow(True)
    source.append(TODAY, entry(3, "e3"))
    vm.tick(visible=True)
    assert vm.selected is None
    assert messages(vm) == ["e2", "e3"]


def test_row_cap_keeps_the_selection_on_the_same_entry() -> None:
    source = FakeLogSource({TODAY: [entry(1, "e1"), entry(2, "e2")]})
    vm = make_vm(source, row_cap=2)
    vm.refresh()
    vm.select(1)
    vm.set_follow(True)
    source.append(TODAY, entry(3, "e3"))
    vm.tick(visible=True)
    selected = vm.selected
    assert selected is not None
    assert selected.message == "e2"
    assert [row.entry for row in vm.rows] == [0, 1]


def test_selection_gives_the_whole_entry() -> None:
    source = FakeLogSource(
        {TODAY: [entry(1, "Failed", level="ERROR", extra=("Traceback line 1", "Line 2"))]}
    )
    vm = make_vm(source)
    vm.refresh()
    vm.select(0)
    selected = vm.selected
    assert selected is not None
    assert (selected.pid, selected.program, selected.logger) == (
        7,
        "desktop app",
        "docsearch.start",
    )
    assert selected.level == "ERROR"
    assert selected.extra == ("Traceback line 1", "Line 2")
    assert selected.time == "2026-12-18 09:01:00.000"
    assert selected.copy_text == (
        "2026-12-18 09:01:00.000 ERROR desktop app [7] docsearch.start Failed\n"
        "Traceback line 1\nLine 2"
    )


def test_select_none_or_unknown_row_clears_the_selection() -> None:
    source = FakeLogSource({TODAY: [entry(1)]})
    vm = make_vm(source)
    vm.refresh()
    vm.select(0)
    vm.select(9)
    assert vm.selected is None
    vm.select(0)
    vm.select(None)
    assert vm.selected is None


def test_copy_text_of_the_selection_or_of_every_shown_row() -> None:
    source = FakeLogSource({TODAY: [entry(1, "e1"), entry(2, "e2", extra=("more",))]})
    vm = make_vm(source)
    vm.refresh()
    everything = vm.copy_text()
    assert everything == (
        "2026-12-18 09:01:00.000 INFO desktop app [7] docsearch.start e1\n"
        "2026-12-18 09:02:00.000 INFO desktop app [7] docsearch.start e2\nmore"
    )
    assert vm.notice == "log.copied"
    assert vm.notice_count == 2
    vm.select(1)
    picked = vm.copy_text()
    assert picked.endswith("e2\nmore")
    assert "e1" not in picked
    assert vm.notice_count == 1


# Stale reads and busy state


def test_stale_read_is_dropped() -> None:
    runner = DeferredRunner()
    source = FakeLogSource(
        {TODAY: [entry(1, "info", level="INFO"), entry(2, "bad", level="ERROR")]}
    )
    vm = make_vm(source, runner=runner)
    vm.refresh()
    vm.set_level("error")
    assert len(runner.jobs) == 2
    runner.run_at(1)
    runner.run_at(0)
    assert messages(vm) == ["bad"]


# Typed getters: a plain attribute check after another check on it would be narrowed by mypy.


def error_of(vm: LogViewModel) -> str | None:
    return vm.error


def contains_of(vm: LogViewModel) -> str | None:
    return vm.contains


def level_of(vm: LogViewModel) -> LevelFilter:
    return vm.level


# Open log folder (M13-T22): the opener selects a file; the fake opener knows which exist.

OPEN_FOLDER_FOLDER = Path("fictional-logs")


class FakeOpener:
    """Records each request; a path that is not in ``existing`` fails as a moved file does."""

    def __init__(self, existing: set[Path]) -> None:
        self.existing = existing
        self.calls: list[tuple[Path, int, bool]] = []

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        self.calls.append((path, page, in_folder))
        if path not in self.existing:
            raise DocSearchError("moved or deleted", path=path)
        return path


def make_folder_vm(
    source: FakeLogSource,
    opener: FakeOpener | None,
    folder: Path | None = OPEN_FOLDER_FOLDER,
) -> LogViewModel:
    return LogViewModel(
        source,
        english_catalog(),
        runner=sync_runner,
        today=lambda: TODAY,
        opener=opener,
        folder=folder,
    )


def test_open_log_folder_selects_the_shown_days_file() -> None:
    source = FakeLogSource({TODAY: [entry(1)], YESTERDAY: [entry(2)]})
    opener = FakeOpener({OPEN_FOLDER_FOLDER / log_file_name(TODAY)})
    vm = make_folder_vm(source, opener)
    vm.refresh()

    vm.open_log_folder()

    assert opener.calls == [(OPEN_FOLDER_FOLDER / log_file_name(TODAY), 1, True)]
    assert error_of(vm) is None


def test_open_log_folder_falls_back_to_the_newest_day_with_a_file() -> None:
    source = FakeLogSource({YESTERDAY: [entry(2)]})
    opener = FakeOpener({OPEN_FOLDER_FOLDER / log_file_name(YESTERDAY)})
    vm = make_folder_vm(source, opener)
    vm.refresh()

    vm.open_log_folder()

    assert opener.calls[-1] == (OPEN_FOLDER_FOLDER / log_file_name(YESTERDAY), 1, True)
    assert error_of(vm) is None


def test_open_log_folder_without_any_file_sets_the_error() -> None:
    opener = FakeOpener(set())
    vm = make_folder_vm(FakeLogSource(), opener)
    vm.refresh()

    vm.open_log_folder()

    assert error_of(vm) == "log.open_folder_failed"
    assert vm.notice is None


def test_open_log_folder_without_an_opener_sets_the_error() -> None:
    vm = make_folder_vm(FakeLogSource({TODAY: [entry(1)]}), None)
    vm.refresh()

    vm.open_log_folder()

    assert error_of(vm) == "log.open_folder_failed"


def test_open_log_folder_without_a_folder_never_opens() -> None:
    opener = FakeOpener({OPEN_FOLDER_FOLDER / log_file_name(TODAY)})
    vm = make_folder_vm(FakeLogSource({TODAY: [entry(1)]}), opener, folder=None)
    vm.refresh()

    vm.open_log_folder()

    assert opener.calls == []
    assert error_of(vm) == "log.open_folder_failed"
