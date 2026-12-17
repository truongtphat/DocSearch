"""CLI = app parity for Retry (M13-T18): the same index gives the same files re-queued.

Two copies of one synthetic index are made. On one, the ``retry`` command runs; on the other, the
problems view model (the Problems tab) runs the same action. Afterwards the failure rows and the
file rows must be equal. No Qt is needed: the view model is plain Python.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.index.migrate import open_migrated_index
from docsearch.services.status import StatusService
from tests.gui.search_fakes import sync_runner
from tests.support.retry_index import (
    RETRYABLE_COUNT,
    failure_rows,
    file_rows,
    retryable_path,
    seed_failures,
)


@pytest.fixture
def copies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    """(CLI data folder, app data folder, source folder): the same index in both data folders."""
    folder = tmp_path / "Synthetic Folder"
    cli_dir = tmp_path / "cli-data"
    app_dir = tmp_path / "app-data-copy"
    cli_dir.mkdir()
    app_dir.mkdir()
    seed_failures(cli_dir / DB_FILE_NAME, folder)
    shutil.copy2(cli_dir / DB_FILE_NAME, app_dir / DB_FILE_NAME)
    monkeypatch.setenv(ENV_DATA_DIR, str(cli_dir))
    return cli_dir, app_dir, folder


def _view_model(app_dir: Path) -> ProblemsViewModel:
    service = StatusService(
        connect=lambda: open_migrated_index(app_dir / DB_FILE_NAME),
        exists=lambda: True,
    )
    return ProblemsViewModel(service, runner=sync_runner)


def test_retry_all_on_the_command_line_and_in_the_app_move_the_same_files(
    copies: tuple[Path, Path, Path],
) -> None:
    cli_dir, app_dir, _folder = copies
    before = len(failure_rows(cli_dir / DB_FILE_NAME))
    runner = CliRunner()

    cli_result = runner.invoke(app, ["--json", "retry", "--all"])
    _view_model(app_dir).retry_all()

    assert cli_result.exit_code == ExitCode.OK
    assert json.loads(cli_result.stdout) == {"queued": RETRYABLE_COUNT}
    assert before - len(failure_rows(cli_dir / DB_FILE_NAME)) == RETRYABLE_COUNT
    assert failure_rows(cli_dir / DB_FILE_NAME) == failure_rows(app_dir / DB_FILE_NAME)
    assert file_rows(cli_dir / DB_FILE_NAME) == file_rows(app_dir / DB_FILE_NAME)


def test_retry_of_one_file_on_the_command_line_and_in_the_app_move_the_same_file(
    copies: tuple[Path, Path, Path],
) -> None:
    cli_dir, app_dir, folder = copies
    target = retryable_path(folder, 1)
    app_service = StatusService(
        connect=lambda: open_migrated_index(app_dir / DB_FILE_NAME),
        exists=lambda: True,
    )
    (problem,) = [item for item in app_service.problems(10, 0) if item.path == target]
    assert problem.file_id is not None
    before = len(failure_rows(app_dir / DB_FILE_NAME))
    runner = CliRunner()

    cli_result = runner.invoke(app, ["retry", str(target)])
    _view_model(app_dir).retry(problem.file_id)

    assert cli_result.exit_code == ExitCode.OK
    assert "Queued 1 file(s)" in cli_result.stdout
    assert failure_rows(cli_dir / DB_FILE_NAME) == failure_rows(app_dir / DB_FILE_NAME)
    assert file_rows(cli_dir / DB_FILE_NAME) == file_rows(app_dir / DB_FILE_NAME)
    assert len(failure_rows(app_dir / DB_FILE_NAME)) == before - 1
