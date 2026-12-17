"""``LogService``: reading the daily log files (M13-T19, D-101).

Synthetic lines only. Every file is written into the test's own temporary folder.
"""

from __future__ import annotations

import time
from datetime import date, datetime
from pathlib import Path
from typing import BinaryIO

import pytest

import docsearch.services.logs as logs_module
from docsearch.common.logging import log_file_name
from docsearch.domain.log_entry import LogEntry
from docsearch.services.log_parse import LogFilter, parse_lines
from docsearch.services.logs import LogService

DAY = date(2026, 12, 10)
START = (
    "2026-12-10 08:00:00,000 [100] INFO docsearch.start: cli started: DocSearch 1.0, Python 3.12"
)


def _line(
    message: str,
    *,
    second: int = 0,
    pid: int = 100,
    level: str = "INFO",
    logger: str = "docsearch.search",
) -> str:
    return f"2026-12-10 09:00:{second:02d},123 [{pid}] {level} {logger}: {message}"


def _write(folder: Path, text: str, day: date = DAY) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / log_file_name(day)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def test_one_line_gives_every_field(tmp_path: Path) -> None:
    _write(tmp_path, _line("Opened a synthetic folder", level="WARNING", pid=7) + "\n")

    tail = LogService(tmp_path).tail(DAY)

    assert len(tail.entries) == 1
    entry = tail.entries[0]
    assert entry.time.isoformat() == "2026-12-10T09:00:00.123000"
    assert (entry.pid, entry.level, entry.logger) == (7, "WARNING", "docsearch.search")
    assert entry.message == "Opened a synthetic folder"
    assert entry.extra == ()
    assert entry.program == "?"


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_every_level_name_is_read(level: str) -> None:
    entries = parse_lines([_line("x", level=level)], DAY)

    assert [entry.level for entry in entries] == [level]


def test_a_traceback_joins_the_entry_it_follows(tmp_path: Path) -> None:
    text = "\n".join(
        [
            _line("unexpected error", level="CRITICAL"),
            "Traceback (most recent call last):",
            '  File "synthetic.py", line 3, in run',
            "ValueError: synthetic failure",
            _line("next entry", second=5),
        ]
    )
    _write(tmp_path, text + "\n")

    entries = LogService(tmp_path).tail(DAY).entries

    assert [entry.message for entry in entries] == ["unexpected error", "next entry"]
    assert entries[0].extra == (
        "Traceback (most recent call last):",
        '  File "synthetic.py", line 3, in run',
        "ValueError: synthetic failure",
    )
    assert entries[1].extra == ()


def test_a_line_without_an_entry_start_is_kept_as_info_at_midnight(tmp_path: Path) -> None:
    _write(tmp_path, "stray text at the start\n" + _line("later") + "\n")

    entries = LogService(tmp_path).tail(DAY).entries

    assert entries[0].message == "stray text at the start"
    assert entries[0].level == "INFO"
    assert entries[0].program == "?"
    assert entries[0].time.isoformat() == "2026-12-10T00:00:00"
    assert entries[1].message == "later"


def test_a_bad_line_after_an_entry_joins_that_entry(tmp_path: Path) -> None:
    _write(tmp_path, _line("first") + "\nsynthetic continuation\n")

    entries = LogService(tmp_path).tail(DAY).entries

    assert len(entries) == 1
    assert entries[0].extra == ("synthetic continuation",)


def test_vietnamese_utf8_is_read_and_searched(tmp_path: Path) -> None:
    _write(tmp_path, _line("Đã mở tệp Hóa đơn mẫu") + "\n")
    service = LogService(tmp_path)

    entry = service.tail(DAY).entries[0]
    found = service.tail(DAY, contains="hóa ĐƠN").entries

    assert entry.message == "Đã mở tệp Hóa đơn mẫu"
    assert [item.message for item in found] == ["Đã mở tệp Hóa đơn mẫu"]


def test_bad_utf8_bytes_are_replaced_not_fatal(tmp_path: Path) -> None:
    tmp_path.mkdir(exist_ok=True)
    raw = _line("broken ").encode() + b"\xff bytes\n"
    (tmp_path / log_file_name(DAY)).write_bytes(raw)

    entries = LogService(tmp_path).tail(DAY).entries

    assert len(entries) == 1
    assert entries[0].message == "broken � bytes"


def test_level_filters_keep_warnings_and_errors_only(tmp_path: Path) -> None:
    text = "\n".join(
        [
            _line("info line", level="INFO"),
            _line("warning line", second=1, level="WARNING"),
            _line("error line", second=2, level="ERROR"),
            _line("critical line", second=3, level="CRITICAL"),
        ]
    )
    _write(tmp_path, text + "\n")
    service = LogService(tmp_path)

    warnings = service.tail(DAY, min_level="warning").entries
    errors = service.tail(DAY, min_level="error").entries

    assert [entry.message for entry in warnings] == ["warning line", "error line", "critical line"]
    assert [entry.message for entry in errors] == ["error line", "critical line"]


def test_contains_is_case_insensitive_and_searches_extra_lines(tmp_path: Path) -> None:
    text = "\n".join(
        [
            _line("plain message", second=1),
            _line("failure", second=2, level="ERROR"),
            "KeyError: Synthetic-Token",
        ]
    )
    _write(tmp_path, text + "\n")

    found = LogService(tmp_path).tail(DAY, contains="synthetic-token").entries

    assert [entry.message for entry in found] == ["failure"]


def test_tail_returns_the_newest_entries_oldest_first(tmp_path: Path) -> None:
    lines = [_line(f"entry {index:03d}", second=index % 60) for index in range(500)]
    _write(tmp_path, "\n".join(lines) + "\n")

    tail = LogService(tmp_path).tail(DAY, limit=5)

    assert [entry.message for entry in tail.entries] == [f"entry {i:03d}" for i in range(495, 500)]


def test_end_offset_is_the_file_size_of_a_complete_file(tmp_path: Path) -> None:
    path = _write(tmp_path, _line("one") + "\n")

    assert LogService(tmp_path).tail(DAY).end_offset == path.stat().st_size


def test_a_line_still_being_written_is_left_for_later(tmp_path: Path) -> None:
    complete = _line("complete") + "\n"
    path = _write(tmp_path, complete + _line("still writing")[:30])

    tail = LogService(tmp_path).tail(DAY)

    assert [entry.message for entry in tail.entries] == ["complete"]
    assert tail.end_offset == len(complete.encode())
    assert path.stat().st_size > tail.end_offset


def _big_file(folder: Path, megabytes: int) -> Path:
    line = _line("synthetic bulk entry with some padding text " * 2)
    count = megabytes * 1024 * 1024 // (len(line) + 1)
    return _write(folder, "".join(f"{line}\n" for _ in range(count)))


class _CountingFile:
    """Wraps a binary file and counts the bytes read from it."""

    def __init__(self, real: BinaryIO) -> None:
        self._real = real
        self.read_bytes = 0

    def read(self, size: int = -1) -> bytes:
        data = self._real.read(size)
        self.read_bytes += len(data)
        return data

    def seek(self, offset: int, whence: int = 0) -> int:
        return self._real.seek(offset, whence)

    def __enter__(self) -> _CountingFile:
        return self

    def __exit__(self, *exc: object) -> None:
        self._real.close()


def test_a_large_file_is_read_backwards_in_small_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _big_file(tmp_path, 25)
    counters: list[_CountingFile] = []

    def counting_open(name: Path, mode: str) -> _CountingFile:
        real = open(name, "rb")  # noqa: SIM115, PTH123 - closed by the counter's __exit__; builtin open is patched
        counter = _CountingFile(real)
        assert mode == "rb"
        counters.append(counter)
        return counter

    monkeypatch.setattr(logs_module, "open", counting_open, raising=False)
    started = time.perf_counter()

    tail = LogService(tmp_path).tail(DAY, limit=5)

    elapsed = time.perf_counter() - started
    assert len(tail.entries) == 5
    assert tail.end_offset == path.stat().st_size
    assert counters[0].read_bytes < 1024 * 1024
    assert counters[0].read_bytes * 20 < path.stat().st_size
    assert elapsed < 1.0


def test_since_returns_only_lines_appended_after_the_offset(tmp_path: Path) -> None:
    path = _write(tmp_path, _line("before") + "\n")
    service = LogService(tmp_path)
    offset = service.tail(DAY).end_offset

    _append(path, _line("after one", second=1) + "\n" + _line("after two", second=2) + "\n")
    new = service.since(DAY, offset)

    assert [entry.message for entry in new.entries] == ["after one", "after two"]
    assert new.end_offset == path.stat().st_size
    assert service.since(DAY, new.end_offset).entries == ()


def test_since_restarts_from_zero_after_truncation(tmp_path: Path) -> None:
    path = _write(tmp_path, _line("old text that is long enough to be bigger") + "\n" * 3)
    service = LogService(tmp_path)
    offset = service.tail(DAY).end_offset

    path.write_text(_line("new") + "\n", encoding="utf-8", newline="\n")
    result = service.since(DAY, offset)

    assert [entry.message for entry in result.entries] == ["new"]
    assert result.end_offset == path.stat().st_size


def test_a_missing_day_gives_an_empty_tail(tmp_path: Path) -> None:
    service = LogService(tmp_path / "no-such-folder")

    assert service.tail(DAY).entries == ()
    assert service.tail(DAY).end_offset == 0
    assert service.since(DAY, 10).entries == ()
    assert service.since(DAY, 10).end_offset == 0


def test_a_deleted_file_gives_an_empty_result(tmp_path: Path) -> None:
    path = _write(tmp_path, _line("gone") + "\n")
    service = LogService(tmp_path)
    offset = service.tail(DAY).end_offset

    path.unlink()

    assert service.tail(DAY).entries == ()
    assert service.since(DAY, offset).end_offset == 0


def test_a_locked_file_gives_an_empty_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path, _line("locked") + "\n")

    def locked_open(name: Path, mode: str) -> BinaryIO:
        raise PermissionError("synthetic lock")

    monkeypatch.setattr(logs_module, "open", locked_open, raising=False)
    service = LogService(tmp_path)

    assert service.tail(DAY).entries == ()
    assert service.tail(DAY).end_offset == 0
    assert service.since(DAY, 5).entries == ()


def test_the_program_comes_from_the_start_up_line_of_the_same_pid(tmp_path: Path) -> None:
    desktop = (
        "2026-12-10 08:01:00,000 [200] INFO docsearch.start: desktop app started: DocSearch 1.0"
    )
    text = "\n".join(
        [
            START,
            _line("from cli", second=1, pid=100),
            desktop,
            _line("from desktop", second=2, pid=200),
            _line("unknown process", second=3, pid=300),
        ]
    )
    _write(tmp_path, text + "\n")

    programs = {entry.message: entry.program for entry in LogService(tmp_path).tail(DAY).entries}

    assert programs["from cli"] == "cli"
    assert programs["from desktop"] == "desktop app"
    assert programs["unknown process"] == "?"


def test_days_are_newest_first_and_other_names_are_ignored(tmp_path: Path) -> None:
    for day in (date(2026, 12, 1), date(2026, 12, 10)):
        _write(tmp_path, _line("x") + "\n", day=day)
    (tmp_path / "docsearch.log").write_text("old single file\n", encoding="utf-8")
    (tmp_path / "docsearch-2026-13-40.log").write_text("bad date\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a log\n", encoding="utf-8")

    assert LogService(tmp_path).days() == (date(2026, 12, 10), date(2026, 12, 1))


def test_days_of_a_missing_folder_is_empty(tmp_path: Path) -> None:
    assert LogService(tmp_path / "missing").days() == ()


def test_log_filter_keeps_by_level_and_text() -> None:
    entry = LogEntry(
        time=datetime(2026, 12, 10, 9, 0, 0),
        pid=1,
        program="?",
        level="WARNING",
        logger="docsearch.search",
        message="Synthetic Warning",
    )

    assert LogFilter("warning", "SYNTHETIC").keeps(entry)
    assert not LogFilter("error").keeps(entry)
    assert not LogFilter("all", "missing word").keeps(entry)
