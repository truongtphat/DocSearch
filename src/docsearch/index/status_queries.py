"""SQL for the status report: file and failure counts (M3-T11).

Only counts are read here, never paths or document text. The OCR queue counts come from
``index/ocr_jobs.py`` and the last run from ``index/bookkeeping.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import CurrentActivity, Problem
from docsearch.index.bookkeeping import RunRepository
from docsearch.index.db import IndexConnection


def latest_run(conn: IndexConnection) -> RunSummary | None:
    """Return the newest indexing run, or ``None`` when none was started."""
    return RunRepository(conn).latest()


def files_by_state(conn: IndexConnection) -> Mapping[FileState, int]:
    """Return the number of files in each state that occurs in the index."""
    rows = conn.execute("SELECT state, COUNT(*) FROM files GROUP BY state").fetchall()
    return {FileState(str(state)): int(str(count)) for state, count in rows}


def files_by_kind(conn: IndexConnection) -> Mapping[FileKind, int]:
    """Return the number of files per kind, leaving out failed files.

    A kind string the index does not know maps to ``FileKind.UNKNOWN``.
    """
    rows = conn.execute(
        "SELECT kind, COUNT(*) FROM files WHERE state <> ? GROUP BY kind",
        (FileState.FAILED.value,),
    ).fetchall()
    counts: dict[FileKind, int] = {}
    for kind, count in rows:
        key = _known_kind(str(kind))
        counts[key] = counts.get(key, 0) + int(str(count))
    return counts


def _known_kind(raw: str) -> FileKind:
    try:
        return FileKind(raw)
    except ValueError:
        return FileKind.UNKNOWN


def stored_pages(conn: IndexConnection) -> int:
    """Return the number of rows in ``pages`` (pages, sections and sheets of all files)."""
    row = conn.execute("SELECT COUNT(*) FROM pages").fetchone()
    return 0 if row is None else int(str(row[0]))


def failures_by_reason(conn: IndexConnection) -> Mapping[FailureReason, int]:
    """Return the number of failed paths for each reason that occurs in the index."""
    rows = conn.execute("SELECT reason, COUNT(*) FROM failures GROUP BY reason").fetchall()
    return {FailureReason(str(reason)): int(str(count)) for reason, count in rows}


def current_activity(conn: IndexConnection) -> CurrentActivity | None:
    """Return the file and page a worker is reading now, or ``None`` when none is running."""
    row = conn.execute(
        "SELECT f.path, o.page, f.page_count FROM ocr_jobs o "
        "JOIN files f ON f.id = o.file_id WHERE o.state = 'running' "
        "ORDER BY o.file_id, o.page LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    count = row[2]
    return CurrentActivity(
        path=Path(str(row[0])),
        page=int(str(row[1])),
        page_count=None if count is None else int(str(count)),
    )


def recent_runs(conn: IndexConnection, limit: int) -> tuple[RunSummary, ...]:
    """Return up to ``limit`` newest indexing runs, newest first."""
    return RunRepository(conn).recent(limit)


def problems(conn: IndexConnection, limit: int, offset: int) -> tuple[Problem, ...]:
    """Return one page of failed paths in the order they were first recorded.

    Only the requested page is read; the list of all failures is never built here.
    """
    rows = conn.execute(
        "SELECT file_id, path, reason FROM failures ORDER BY id LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return tuple(_problem(row) for row in rows)


def problem_by_path(conn: IndexConnection, path: Path) -> Problem | None:
    """Return the failure row of ``path``: exact match first, then a case-insensitive match
    (Windows paths); ``None`` when the path is not in the problem list."""
    row = conn.execute(
        "SELECT file_id, path, reason FROM failures WHERE path = ? LIMIT 1", (str(path),)
    ).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT file_id, path, reason FROM failures WHERE path = ? COLLATE NOCASE LIMIT 1",
            (str(path),),
        ).fetchone()
    return None if row is None else _problem(row)


def _problem(row: Sequence[object]) -> Problem:
    return Problem(
        file_id=None if row[0] is None else int(str(row[0])),
        path=Path(str(row[1])),
        reason=FailureReason(str(row[2])),
    )


def problem_count(conn: IndexConnection) -> int:
    """Return the number of failed paths."""
    row = conn.execute("SELECT COUNT(*) FROM failures").fetchone()
    return 0 if row is None else int(str(row[0]))


def max_failure_id(conn: IndexConnection) -> int:
    """Return the newest failure row id, or 0 when there is no failure (M5-T09)."""
    row = conn.execute("SELECT COALESCE(MAX(id), 0) FROM failures").fetchone()
    return 0 if row is None else int(str(row[0]))


def failures_after(conn: IndexConnection, failure_id: int) -> int:
    """Return how many failure rows have an id above ``failure_id`` (M5-T09)."""
    row = conn.execute("SELECT COUNT(*) FROM failures WHERE id > ?", (failure_id,)).fetchone()
    return 0 if row is None else int(str(row[0]))


def finished_runs_of_kind(
    conn: IndexConnection, kind: RunKind, since: str | None, limit: int
) -> tuple[RunSummary, ...]:
    """Return up to ``limit`` finished runs of ``kind``, newest first (M5-T09).

    ``since`` is a timestamp in the stored text form; only runs that started after it are
    returned. ``None`` means no time limit.
    """
    if since is None:
        rows = conn.execute(
            "SELECT id FROM runs WHERE kind = ? AND finished IS NOT NULL ORDER BY id DESC LIMIT ?",
            (str(kind), limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id FROM runs WHERE kind = ? AND finished IS NOT NULL AND started > ? "
            "ORDER BY id DESC LIMIT ?",
            (str(kind), since, limit),
        ).fetchall()
    repo = RunRepository(conn)
    runs = (repo.get(int(str(row[0]))) for row in rows)
    return tuple(run for run in runs if run is not None)


def folder_row(conn: IndexConnection, root: Path) -> tuple[int, str | None] | None:
    """Return the file count and the stored last-checked text of the watched folder ``root``.

    The count leaves out failed files, as :func:`files_by_kind` does. The path match ignores
    case (Windows paths). ``None`` when the index does not know the folder yet.
    """
    row = conn.execute(
        "SELECT id, last_seen FROM roots WHERE path = ? COLLATE NOCASE LIMIT 1", (str(root),)
    ).fetchone()
    if row is None:
        return None
    count = conn.execute(
        "SELECT COUNT(*) FROM files WHERE root_id = ? AND state <> ?",
        (row[0], FileState.FAILED.value),
    ).fetchone()
    seen = None if row[1] is None else str(row[1])
    return (0 if count is None else int(str(count[0])), seen)
