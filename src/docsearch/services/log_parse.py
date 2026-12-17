"""Parser for the daily log files (M13-T19, D-101).

An entry starts with ``<time> [<pid>] <LEVEL> <logger>: <message>`` (``common/logging.py``).
Each following line that is not an entry start belongs to that entry (tracebacks). A line
with no entry before it becomes an ``INFO`` entry of program ``?`` at the day's midnight.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, time
from typing import Literal

from docsearch.domain.log_entry import LogEntry

UNKNOWN = "?"
UNKNOWN_PID = 0
LevelFilter = Literal["all", "warning", "error"]
_STAMP_FORMAT = "%Y-%m-%d %H:%M:%S,%f"
_LEVEL_RANK = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
_MIN_RANK: dict[LevelFilter, int] = {"all": 0, "warning": 30, "error": 40}
_FIRST_LINE = re.compile(
    r"(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) \[(?P<pid>\d+)\] "
    r"(?P<level>DEBUG|INFO|WARNING|ERROR|CRITICAL) (?P<logger>\S+?): ?(?P<message>.*)$"
)
_START_LINE = re.compile(r"(?P<program>.+?) started: DocSearch ")


@dataclass(frozen=True, slots=True)
class LogFilter:
    """Which entries a read keeps: a minimum level and an optional case-insensitive substring."""

    min_level: LevelFilter = "all"
    contains: str | None = None

    def keeps(self, entry: LogEntry) -> bool:
        """True when the entry is at or above the minimum level and holds ``contains``."""
        if _LEVEL_RANK[entry.level] < _MIN_RANK[self.min_level]:
            return False
        if not self.contains:
            return True
        text = "\n".join((entry.message, *entry.extra))
        return self.contains.casefold() in text.casefold()


def parse_head(line: str) -> LogEntry | None:
    """The entry that starts with ``line``, or None when the line is not an entry start."""
    match = _FIRST_LINE.match(line)
    if match is None:
        return None
    try:
        stamp = datetime.strptime(match.group("ts"), _STAMP_FORMAT)
    except ValueError:
        return None
    return LogEntry(
        time=stamp,
        pid=int(match.group("pid")),
        program=UNKNOWN,
        level=str(match.group("level")),
        logger=str(match.group("logger")),
        message=str(match.group("message")),
    )


def parse_lines(lines: Sequence[str], day: date) -> list[LogEntry]:
    """Entries of ``lines`` in order. ``day`` dates a leading line that has no entry start."""
    entries: list[LogEntry] = []
    current: LogEntry | None = None
    extra: list[str] = []
    for line in lines:
        head = parse_head(line)
        if head is not None:
            if current is not None:
                entries.append(replace(current, extra=tuple(extra)))
            current, extra = head, []
        elif current is None:
            current, extra = _orphan(line, day), []
        else:
            extra.append(line)
    if current is not None:
        entries.append(replace(current, extra=tuple(extra)))
    return entries


def _orphan(line: str, day: date) -> LogEntry:
    midnight = datetime.combine(day, time.min)
    return LogEntry(
        time=midnight,
        pid=UNKNOWN_PID,
        program=UNKNOWN,
        level="INFO",
        logger=UNKNOWN,
        message=line,
    )


def remember_starts(starts: dict[int, str], entries: Iterable[LogEntry]) -> None:
    """Record the program name of each start-up line in ``entries`` (first one per pid wins)."""
    for entry in entries:
        match = _START_LINE.match(entry.message)
        if match is not None:
            starts.setdefault(entry.pid, str(match.group("program")))


def with_programs(entries: Sequence[LogEntry], starts: dict[int, str]) -> list[LogEntry]:
    """``entries`` with the program of each process id taken from ``starts``."""
    return [replace(entry, program=starts.get(entry.pid, UNKNOWN)) for entry in entries]
