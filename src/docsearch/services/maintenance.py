"""Index maintenance (M5-T08): estimate a rebuild, rebuild the index, delete the index.

Only files inside the app data folder are ever removed. A target outside that folder, or inside
one of the configured source folders, is refused with ``MaintenanceError`` before anything is
deleted. The originals are never opened for writing. The caller stops the indexer before a
rebuild or a delete and starts it again afterwards.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import DB_FILE_NAME, app_data_dir
from docsearch.domain.status import StatusReport
from docsearch.index.db import IndexConnection
from docsearch.services.copy_store import COPIES_DIR
from docsearch.services.indexing import open_default_index
from docsearch.services.survey import DEFAULT_SEC_PER_PAGE

SECONDS_PER_HOUR = 3600.0
HOURS_DIGITS = 1
# SQLite side files that belong to the index database.
_DB_SIDE_SUFFIXES: tuple[str, ...] = ("-wal", "-shm", "-journal")


class MaintenanceError(DocSearchError):
    """A maintenance step refused to touch a path (outside the data folder or under a root)."""


@dataclass(frozen=True, slots=True)
class RebuildEstimate:
    """What a rebuild would cost. Every value is ``None`` when it cannot be known.

    Attributes:
        files: Files the index knows about now.
        pages: OCR pages the index queues now (the scanned pages a rebuild must read again).
        hours: Estimated OCR time in hours, one decimal place.
    """

    files: int | None = None
    pages: int | None = None
    hours: float | None = None

    @property
    def known(self) -> bool:
        """True when a time estimate exists."""
        return self.hours is not None


class StatusSource(Protocol):
    """The part of ``StatusService`` the estimate reads."""

    def snapshot(self) -> StatusReport:
        """The status of the index now."""
        ...


def _data_dir() -> Path:
    return app_data_dir()


def estimated_hours(pages: int, pages_per_minute: float | None) -> float:
    """Hours to OCR ``pages``: at the measured rate, else at the survey's default speed."""
    if pages_per_minute is not None and pages_per_minute > 0:
        return round(pages / pages_per_minute / 60, HOURS_DIGITS)
    return round(pages * DEFAULT_SEC_PER_PAGE / SECONDS_PER_HOUR, HOURS_DIGITS)


class MaintenanceService:
    """Estimates and performs the rebuild and the delete of the index."""

    def __init__(
        self,
        status: StatusSource,
        *,
        data_dir: Callable[[], Path] = _data_dir,
        connect: Callable[[], IndexConnection] = open_default_index,
    ) -> None:
        self._status = status
        self._data_dir = data_dir
        self._connect = connect

    def estimate_rebuild(self, roots: Sequence[Path]) -> RebuildEstimate:
        """Estimate the OCR time of a rebuild from the index; unknown when there is no data."""
        if not roots:
            return RebuildEstimate()
        report = self._status.snapshot()
        if not report.indexed:
            return RebuildEstimate()
        pages = report.ocr.total
        files = sum(report.files_by_state.values())
        hours = estimated_hours(pages, report.ocr.pages_per_minute)
        return RebuildEstimate(files=files, pages=pages, hours=hours)

    def rebuild_index(self, roots: Sequence[Path]) -> None:
        """Delete the index file and the copies folder, then create an empty index again.

        The configuration file is not touched. The indexer must be stopped by the caller.
        """
        self.delete_index(roots)
        self._connect().close()

    def delete_index(self, roots: Sequence[Path]) -> None:
        """Delete the index database (with its side files) and the copies folder."""
        for target in self._targets():
            self.remove_inside_data(target, roots)

    def remove_inside_data(self, target: Path, roots: Sequence[Path]) -> None:
        """Delete ``target`` (a file or a folder) if it lies inside the data folder.

        Raises ``MaintenanceError`` and deletes nothing when ``target``, after ``resolve()``
        (symlinks and ``..`` included), is outside the data folder, is the data folder itself,
        or lies inside one of ``roots``.
        """
        data = self._data_dir().resolve()
        resolved = target.resolve()
        if resolved == data or not resolved.is_relative_to(data):
            raise MaintenanceError("refused: the path is outside the app data folder", path=target)
        for root in roots:
            if resolved.is_relative_to(root.resolve()):
                raise MaintenanceError("refused: the path is inside a source folder", path=target)
        _remove(resolved)

    def _targets(self) -> list[Path]:
        data = self._data_dir()
        index = data / DB_FILE_NAME
        side_files = [index.with_name(index.name + suffix) for suffix in _DB_SIDE_SUFFIXES]
        return [index, *side_files, data / COPIES_DIR]


def _remove(path: Path) -> None:
    try:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    except OSError as exc:
        raise MaintenanceError("cannot delete the index files", path=path) from exc
