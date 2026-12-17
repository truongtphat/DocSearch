"""One entry of the daily log files, as the Log tab and ``docsearch logs`` show it (M13-T19, D-101).

Plain frozen dataclasses. A message is what the program wrote to its log: paths, reason codes
and tracebacks, never document text (D-007).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One logged record.

    Attributes:
        time: Local time of the record (naive, as the log file writes it).
        pid: Process id of the program that wrote it (0 for a line with no entry start).
        program: Name from the process's start-up line (``cli``, ``desktop app``...), or ``?``.
        level: Level name: ``DEBUG``, ``INFO``, ``WARNING``, ``ERROR`` or ``CRITICAL``.
        logger: Logger name, for example ``docsearch.start``.
        message: The text of the first line.
        extra: Following lines of the same entry, such as traceback lines.
    """

    time: datetime
    pid: int
    program: str
    level: str
    logger: str
    message: str
    extra: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LogTail:
    """Entries read by one call, oldest first, and the offset to read from next time.

    Attributes:
        entries: The matching entries, oldest first.
        end_offset: Byte offset just after the last complete line read (0 when the file is
            missing or cannot be read).
    """

    entries: tuple[LogEntry, ...]
    end_offset: int
