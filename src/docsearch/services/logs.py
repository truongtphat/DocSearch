"""Log reader: the days with a log file, the newest entries of a day, and new lines (M13-T19).

Design: D-101. Each call opens the day's file, reads it and closes it, so nothing stays open
(``Delete index`` and log pruning keep working). The newest entries are read backwards in
blocks, so a 25 MB file is never loaded whole. A missing, locked or deleted file gives an empty
result, never an error. Only complete lines are read: a line still being written waits.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import BinaryIO

from docsearch.common.logging import _file_day, log_file_name
from docsearch.domain.log_entry import LogEntry, LogTail
from docsearch.services.log_parse import (
    UNKNOWN_PID,
    LevelFilter,
    LogFilter,
    parse_head,
    parse_lines,
    remember_starts,
    with_programs,
)

BLOCK_BYTES = 64 * 1024
HEAD_BYTES = 512 * 1024  # the start-up lines of the first processes of the day
_EMPTY = LogTail(entries=(), end_offset=0)


@dataclass(slots=True)
class _Scan:
    """What one read needs: the day (for dating orphan lines), the filter, and the programs seen."""

    day: date
    keep: LogFilter
    starts: dict[int, str] = field(default_factory=dict)


class LogService:
    """Reads the daily log files in ``log_dir``. Keeps no open file and no cache between calls."""

    def __init__(self, log_dir: Path) -> None:
        self._dir = log_dir

    def days(self) -> tuple[date, ...]:
        """Days that have a log file, newest first. A missing folder gives no days."""
        try:
            paths = list(self._dir.iterdir())
        except OSError:
            return ()
        days = {day for day in (_file_day(path) for path in paths) if day is not None}
        return tuple(sorted(days, reverse=True))

    def tail(
        self,
        day: date,
        limit: int = 200,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        """The newest ``limit`` matching entries of ``day``, oldest first."""
        scan = _Scan(day, LogFilter(min_level, contains))
        try:
            with open(self._path(day), "rb") as stream:  # noqa: PTH123 - builtin open, so tests can wrap it
                size = stream.seek(0, os.SEEK_END)
                end = _complete_end(stream, size)
                entries = _tail_entries(stream, end, limit, scan)
                return LogTail(entries=_resolve(stream, entries, scan), end_offset=end)
        except OSError:
            return _EMPTY

    def since(
        self,
        day: date,
        offset: int,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        """The matching entries written after ``offset``; a smaller file is read from 0."""
        scan = _Scan(day, LogFilter(min_level, contains))
        try:
            with open(self._path(day), "rb") as stream:  # noqa: PTH123 - builtin open, so tests can wrap it
                size = stream.seek(0, os.SEEK_END)
                start = offset if 0 <= offset <= size else 0
                end = _complete_end(stream, size)
                if end <= start:
                    return LogTail(entries=(), end_offset=end)
                entries = _new_entries(stream, start, end, scan)
                return LogTail(entries=_resolve(stream, entries, scan), end_offset=end)
        except OSError:
            return _EMPTY

    def _path(self, day: date) -> Path:
        return self._dir / log_file_name(day)


def _decode(piece: bytes) -> str:
    return piece.decode("utf-8", errors="replace").rstrip("\r")


def _lines(data: bytes) -> list[str]:
    """The lines of ``data``, which holds whole lines (the last one ends with a newline)."""
    pieces = data.split(b"\n")
    if pieces and pieces[-1] == b"":
        pieces.pop()
    return [_decode(piece) for piece in pieces]


def _complete_end(stream: BinaryIO, size: int) -> int:
    """Offset just after the last newline; a line still being written is left for later."""
    cursor = size
    while cursor > 0:
        step = min(BLOCK_BYTES, cursor)
        begin = cursor - step
        stream.seek(begin)
        found = stream.read(step).rfind(b"\n")
        if found >= 0:
            return begin + found + 1
        cursor = begin
    return 0


def _first_head_offset(body: bytes) -> int | None:
    """Byte offset of the first line of ``body`` that starts an entry, or None."""
    offset = 0
    for piece in body.split(b"\n")[:-1]:
        if parse_head(_decode(piece)) is not None:
            return offset
        offset += len(piece) + 1
    return None


def _window_before(stream: BinaryIO, cursor: int) -> tuple[int, list[str]]:
    """Whole lines ending at ``cursor``, read backwards in blocks.

    Returns the offset where the lines start and their text. The lines begin with an entry's
    first line, unless the offset is 0 (file start), so an entry is never cut in two.
    """
    begin = cursor
    chunk = b""
    while True:
        step = min(BLOCK_BYTES, begin)
        begin -= step
        stream.seek(begin)
        chunk = stream.read(step) + chunk
        if begin == 0:
            return 0, _lines(chunk)
        cut = chunk.find(b"\n")
        if cut < 0:
            continue
        skipped = _first_head_offset(chunk[cut + 1 :])
        if skipped is not None:
            body_start = cut + 1 + skipped
            return begin + body_start, _lines(chunk[body_start:])


def _tail_entries(stream: BinaryIO, end: int, limit: int, scan: _Scan) -> list[LogEntry]:
    """The newest ``limit`` kept entries before ``end``, oldest first."""
    newest: list[LogEntry] = []
    cursor = end
    while cursor > 0 and len(newest) < limit:
        cursor, lines = _window_before(stream, cursor)
        parsed = parse_lines(lines, scan.day)
        remember_starts(scan.starts, parsed)
        for entry in reversed(parsed):
            if scan.keep.keeps(entry):
                newest.append(entry)
                if len(newest) >= limit:
                    break
    newest.reverse()
    return newest


def _read_range(stream: BinaryIO, start: int, end: int) -> bytes:
    """Bytes from ``start`` to ``end``; a partial first line (``start`` mid-line) is skipped."""
    stream.seek(start)
    data = stream.read(end - start)
    if start == 0:
        return data
    stream.seek(start - 1)
    if stream.read(1) == b"\n":
        return data
    cut = data.find(b"\n")
    return data[cut + 1 :] if cut >= 0 else b""


def _new_entries(stream: BinaryIO, start: int, end: int, scan: _Scan) -> list[LogEntry]:
    """The kept entries of the complete lines between ``start`` and ``end``, oldest first."""
    parsed = parse_lines(_lines(_read_range(stream, start, end)), scan.day)
    remember_starts(scan.starts, parsed)
    return [entry for entry in parsed if scan.keep.keeps(entry)]


def _head_starts(stream: BinaryIO) -> dict[int, str]:
    """Program names from the start-up lines in the first block of the file."""
    stream.seek(0)
    starts: dict[int, str] = {}
    for line in _lines(stream.read(HEAD_BYTES)):
        head = parse_head(line)
        if head is not None:
            remember_starts(starts, [head])
    return starts


def _resolve(stream: BinaryIO, entries: Iterable[LogEntry], scan: _Scan) -> tuple[LogEntry, ...]:
    """Attach the program of each entry; the first block of the file is read only when needed."""
    entry_list = list(entries)
    if any(entry.pid != UNKNOWN_PID and entry.pid not in scan.starts for entry in entry_list):
        scan.starts = {**_head_starts(stream), **scan.starts}
    return tuple(with_programs(entry_list, scan.starts))
