"""SQL for the status report: file and failure counts (M3-T11).

Only counts are read here, never paths or document text. The OCR queue counts come from
``index/ocr_jobs.py`` and the last run from ``index/bookkeeping.py``.
"""

from __future__ import annotations

from collections.abc import Mapping

from docsearch.domain.enums import FailureReason, FileState
from docsearch.domain.models import RunSummary
from docsearch.index.bookkeeping import RunRepository
from docsearch.index.db import IndexConnection


def latest_run(conn: IndexConnection) -> RunSummary | None:
    """Return the newest indexing run, or ``None`` when none was started."""
    return RunRepository(conn).latest()


def files_by_state(conn: IndexConnection) -> Mapping[FileState, int]:
    """Return the number of files in each state that occurs in the index."""
    rows = conn.execute("SELECT state, COUNT(*) FROM files GROUP BY state").fetchall()
    return {FileState(str(state)): int(str(count)) for state, count in rows}


def failures_by_reason(conn: IndexConnection) -> Mapping[FailureReason, int]:
    """Return the number of failed paths for each reason that occurs in the index."""
    rows = conn.execute("SELECT reason, COUNT(*) FROM failures GROUP BY reason").fetchall()
    return {FailureReason(str(reason)): int(str(count)) for reason, count in rows}
