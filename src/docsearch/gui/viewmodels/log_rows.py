"""What one Log tab line and the selected entry show, as plain values (M13-T21). No Qt.

Times are formatted here so the view only draws them. Only the text of a logged entry is
copied; nothing is written to a log from this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from docsearch.domain.log_entry import LogEntry, LogTail

TIME_FORMAT: Final = "%H:%M:%S"
_FULL_TIME: Final = {"sep": " ", "timespec": "milliseconds"}


@dataclass(frozen=True, slots=True)
class LogRow:
    """One line of the list.

    Attributes:
        time: ``HH:MM:SS``.
        program: Program name from the log (``cli``, ``desktop app``...).
        level: Level name as logged (``INFO``, ``WARNING``...).
        message: The first line of the message.
        severity: ``normal``, ``warning`` or ``error``, for colouring.
        entry: Position of the entry in the shown entries (for ``LogViewModel.select``).
    """

    time: str
    program: str
    level: str
    message: str
    severity: str
    entry: int


@dataclass(frozen=True, slots=True)
class LogDetail:
    """The selected entry in full. ``copy_text`` is the entry as one block of text."""

    time: str
    pid: int
    program: str
    level: str
    logger: str
    message: str
    extra: tuple[str, ...]
    copy_text: str


def severity_of(level: str) -> str:
    """Colour class of a level name: errors and criticals are ``error``, warnings ``warning``."""
    if level in ("ERROR", "CRITICAL"):
        return "error"
    if level == "WARNING":
        return "warning"
    return "normal"


def entry_text(entry: LogEntry) -> str:
    """The entry as text: a head line (time, level, program, pid, logger, message), then extras."""
    head = (
        f"{entry.time.isoformat(**_FULL_TIME)} {entry.level} {entry.program} "
        f"[{entry.pid}] {entry.logger} {entry.message}"
    )
    return "\n".join((head, *entry.extra))


def row_of(index: int, entry: LogEntry) -> LogRow:
    """The list line of the entry at ``index`` of the shown entries."""
    return LogRow(
        time=entry.time.strftime(TIME_FORMAT),
        program=entry.program,
        level=entry.level,
        message=entry.message,
        severity=severity_of(entry.level),
        entry=index,
    )


def detail_of(entry: LogEntry) -> LogDetail:
    """The selected entry in full."""
    return LogDetail(
        time=entry.time.isoformat(**_FULL_TIME),
        pid=entry.pid,
        program=entry.program,
        level=entry.level,
        logger=entry.logger,
        message=entry.message,
        extra=entry.extra,
        copy_text=entry_text(entry),
    )


@dataclass(frozen=True, slots=True)
class LogPage:
    """What one refresh reads: the days with a file and the newest entries of the shown day."""

    days: tuple[date, ...]
    tail: LogTail


def with_today(days: tuple[date, ...], today: date) -> tuple[date, ...]:
    """The days with a file plus today (offered even without a file), newest first."""
    return tuple(sorted(set(days) | {today}, reverse=True))
