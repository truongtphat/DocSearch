"""The indexer finishes pending folder removals before it scans (M14-T24).

The removal is a recording fake; the index is a temporary file. A failure of the removal is
logged with its type only and does not stop the run.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.models import RunSummary
from docsearch.index.migrate import open_migrated_index
from docsearch.services.folder_removal import RemovalReport
from docsearch.services.indexing import IndexingService


class FakeRemoval:
    """Records the ``kept`` folders of each finish; may be told to raise."""

    def __init__(self, error: Exception | None = None) -> None:
        self.kept: list[tuple[Path, ...]] = []
        self._error = error

    def finish(self, kept: Sequence[Path]) -> RemovalReport:
        self.kept.append(tuple(kept))
        if self._error is not None:
            raise self._error
        return RemovalReport()


def _service(tmp_path: Path, settings: Settings, removal: FakeRemoval) -> IndexingService:
    return IndexingService(
        settings,
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
        removal=removal,
    )


def test_run_finishes_removals_with_the_configured_and_the_run_roots(tmp_path: Path) -> None:
    configured = tmp_path / "docs" / "A"
    run_root = tmp_path / "docs" / "B"
    removal = FakeRemoval()
    settings = Settings(roots=(configured,))

    summary = _service(tmp_path, settings, removal).run(roots=[run_root])

    assert isinstance(summary, RunSummary)
    assert removal.kept == [(configured, run_root)]


def test_a_failed_removal_is_logged_and_the_run_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    removal = FakeRemoval(error=RuntimeError("disk problem"))
    settings = Settings(roots=())

    with caplog.at_level(logging.ERROR, logger="docsearch.indexing"):
        summary = _service(tmp_path, settings, removal).run(roots=[])

    assert isinstance(summary, RunSummary)
    assert removal.kept == [()]
    messages = [record.getMessage() for record in caplog.records]
    assert any("folder removal not finished (RuntimeError)" in text for text in messages)
    assert not any("disk problem" in text for text in messages)


def test_without_a_removal_the_run_is_unchanged(tmp_path: Path) -> None:
    summary = IndexingService(
        Settings(roots=()),
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
    ).run(roots=[])

    assert isinstance(summary, RunSummary)
