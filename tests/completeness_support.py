"""Shared test helper: classify listed files as indexed, failed or silently skipped (M3-T12).

Used by the golden-text accuracy test and by the set C robustness test. Reads the index only.
A file counts as indexed when its row is ``complete``; a failed file has a row in state
``failed`` and a row in ``failures``, so it is classed as failed.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.accuracy.metrics import Completeness, completeness
from docsearch.domain.enums import FileState
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository


def file_completeness(root: Path, db: Path, files: Sequence[str]) -> Completeness:
    """Classify each listed file (relative to ``root``) as indexed, failed or silently skipped."""
    conn = open_migrated_index(db)
    try:
        files_repo = FileRepository(conn)
        failures = FailureRepository(conn)
        indexed = {rel for rel in files if _is_complete(files_repo, root / rel)}
        failed = {rel for rel in files if failures.get(root / rel) is not None}
    finally:
        conn.close()
    return completeness(files, indexed=indexed, failed=failed)


def _is_complete(files_repo: FileRepository, path: Path) -> bool:
    record = files_repo.get_by_path(path)
    return record is not None and record.state is FileState.COMPLETE
