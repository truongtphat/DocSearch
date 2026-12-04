"""Morning summary (M5-T09): what the nightly runs changed since the app window was last opened.

The time of the last dismissed summary is kept in the control key ``summary_seen_at``. When no
summary was ever dismissed, only the newest nightly run is summarised. A summary with no change
at all is ``None``, so the banner never says "nothing changed". Only counts are read; no paths
and no document text.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.codec import from_db_time, to_db_time
from docsearch.index.control import SUMMARY_SEEN_KEY, read_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.status_queries import finished_runs_of_kind
from docsearch.services.indexing import open_default_index, utc_now
from docsearch.services.status import default_index_exists

NIGHTLY_KIND = RunKind.NIGHTLY
# Runs summarised when a summary was dismissed before: one per night, so this is a long time.
SCAN_LIMIT = 366
# Runs summarised when no summary was ever dismissed: only the newest one.
FIRST_LIMIT = 1
NO_RUNS: tuple[RunSummary, ...] = ()


@dataclass(frozen=True, slots=True)
class MorningSummary:
    """Counts of the nightly runs since the last dismissed summary.

    Attributes:
        runs: Nightly runs that were counted.
        new: Files indexed for the first time.
        changed: Files re-indexed because their content changed.
        deleted: Files removed from the index.
        failed: Files that could not be read.
    """

    runs: int
    new: int
    changed: int
    deleted: int
    failed: int


def summarise(runs: Sequence[RunSummary]) -> MorningSummary | None:
    """Add up the runs; ``None`` when none of the files changed (nothing to report)."""
    summary = MorningSummary(
        runs=len(runs),
        new=sum(run.new for run in runs),
        changed=sum(run.changed for run in runs),
        deleted=sum(run.deleted for run in runs),
        failed=sum(run.failed for run in runs),
    )
    if summary.new + summary.changed + summary.deleted + summary.failed == 0:
        return None
    return summary


class MorningSummaryService:
    """Reads the nightly runs and remembers when the summary was last dismissed."""

    def __init__(
        self,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        exists: Callable[[], bool] = default_index_exists,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._connect = connect
        self._exists = exists
        self._clock = clock

    def pending(self) -> MorningSummary | None:
        """The summary since the last dismissal (see :meth:`summary_since`)."""
        return self.summary_since(self.last_seen())

    def summary_since(self, last_seen: datetime | None) -> MorningSummary | None:
        """Summary of the finished nightly runs that started after ``last_seen``.

        ``None`` as ``last_seen`` means no summary was dismissed yet: only the newest run counts.
        """
        if last_seen is None:
            runs = self._read(
                lambda conn: finished_runs_of_kind(conn, NIGHTLY_KIND, None, FIRST_LIMIT), NO_RUNS
            )
        else:
            since = to_db_time(last_seen)
            runs = self._read(
                lambda conn: finished_runs_of_kind(conn, NIGHTLY_KIND, since, SCAN_LIMIT), NO_RUNS
            )
        return summarise(runs)

    def last_seen(self) -> datetime | None:
        """When the summary was last dismissed, or ``None`` when never (or unreadable)."""
        raw = self._read(lambda conn: read_control(conn, SUMMARY_SEEN_KEY), None)
        if raw is None:
            return None
        try:
            return from_db_time(raw)
        except ValueError:
            return None

    def mark_seen(self) -> None:
        """Remember that the summary was dismissed now; the next one starts from here."""
        stamp = to_db_time(self._clock())
        self._read(lambda conn: write_control(conn, SUMMARY_SEEN_KEY, stamp), None)

    def _read[T](self, action: Callable[[IndexConnection], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        if not self._exists():
            return empty
        conn = self._connect()
        try:
            return action(conn)
        finally:
            conn.close()
