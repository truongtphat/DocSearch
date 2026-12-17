"""The collaborator of the Log tab's view model (M13-T21): what it needs from the log service.

A protocol, so the tests pass a fake. ``LogService`` fits it. No Qt.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Protocol

from docsearch.domain.log_entry import LogTail
from docsearch.services.log_parse import LevelFilter


class LogFileOpener(Protocol):
    """The part of ``OpenService`` the Log tab uses: select a file in Explorer."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        """Open ``path``, or select it in Explorer when ``in_folder``; raises on a missing file."""
        ...


class LogSource(Protocol):
    """The part of ``LogService`` the Log tab uses."""

    def days(self) -> tuple[date, ...]:
        """Days that have a log file, newest first."""
        ...

    def tail(
        self,
        day: date,
        limit: int = 200,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        """The newest ``limit`` matching entries of ``day``, oldest first."""
        ...

    def since(
        self,
        day: date,
        offset: int,
        min_level: LevelFilter = "all",
        contains: str | None = None,
    ) -> LogTail:
        """The matching entries written after ``offset``."""
        ...
