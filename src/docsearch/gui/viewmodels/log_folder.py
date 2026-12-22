"""Open log folder for the Log tab (M13-T22): select a daily log file in Explorer. No Qt.

The file is the one of the shown day, or else the newest day that has a file. The tab does not
look at the disk itself: the opener (``OpenService``) checks that the file exists and raises
``FileMovedError`` when it does not, so the next candidate is tried. Paths are built from the
log folder and the day names only; no log text is read here.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.gui.viewmodels.log_ports import LogFileOpener


class LogFolderOpener:
    """Selects the log file of a day in Explorer. Without an opener or a folder it never opens."""

    def __init__(self, opener: LogFileOpener | None, folder: Path | None) -> None:
        self._opener = opener
        self._folder = folder

    @property
    def folder(self) -> Path | None:
        """The folder of the daily log files, or ``None`` when there is none."""
        return self._folder

    def open_newest(self, shown: date, days: Sequence[date]) -> bool:
        """Select the first existing log file among ``shown`` then ``days``; True when one opened.

        Each candidate is tried once. A candidate that cannot be opened (normally a missing file,
        ``FileMovedError``) is skipped; the caller reports a failure only when none opened.
        """
        opener, folder = self._opener, self._folder
        if opener is None or folder is None:
            return False
        for day in dict.fromkeys((shown, *days)):
            if _try_open(opener, folder / log_file_name(day)):
                return True
        return False


def _try_open(opener: LogFileOpener, path: Path) -> bool:
    """Select ``path`` in Explorer; False when it cannot be opened (for example it is gone)."""
    try:
        opener.open_file(path, 1, in_folder=True)
    except DocSearchError:
        return False
    return True
