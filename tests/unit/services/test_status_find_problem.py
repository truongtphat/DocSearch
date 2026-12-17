"""``StatusService.find_problem``: the problem-list row of one path (M13-T18).

Synthetic names only. The index is created in the test's own temporary folder.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason
from docsearch.domain.status import Problem
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.services.status import StatusService

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def _service(index_path: Path) -> StatusService:
    return StatusService(connect=lambda: open_migrated_index(index_path), exists=lambda: True)


def _index_with_failure(folder: Path) -> tuple[Path, Path]:
    """An index holding one failure with no file row; returns (index path, failed path)."""
    index_path = folder / "index.db"
    failed = folder / "Synthetic Folder" / "Broken-Invoice.pdf"
    conn = open_migrated_index(index_path)
    try:
        FailureRepository(conn).record(failed, FailureReason.LOCKED, NOW)
        conn.commit()
    finally:
        conn.close()
    return index_path, failed


def test_an_exact_path_finds_its_problem(tmp_path: Path) -> None:
    index_path, failed = _index_with_failure(tmp_path)

    problem = _service(index_path).find_problem(failed)

    assert problem == Problem(file_id=None, path=failed, reason=FailureReason.LOCKED)


def test_a_path_in_a_different_case_finds_the_same_problem(tmp_path: Path) -> None:
    index_path, failed = _index_with_failure(tmp_path)
    other_case = Path(str(failed).swapcase())

    problem = _service(index_path).find_problem(other_case)

    assert problem is not None
    assert problem.path == failed
    assert problem.reason is FailureReason.LOCKED


def test_an_unknown_path_finds_nothing(tmp_path: Path) -> None:
    index_path, failed = _index_with_failure(tmp_path)

    assert _service(index_path).find_problem(tmp_path / "synthetic-other.pdf") is None
    assert _service(index_path).find_problem(failed.parent) is None


def test_without_an_index_nothing_is_found(tmp_path: Path) -> None:
    service = StatusService(
        connect=lambda: open_migrated_index(tmp_path / "never.db"),
        exists=lambda: False,
    )

    assert service.find_problem(tmp_path / "synthetic.pdf") is None
    assert not (tmp_path / "never.db").exists()
