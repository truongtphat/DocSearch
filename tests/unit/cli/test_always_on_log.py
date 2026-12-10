"""The CLI always writes a diagnostic log to the app data folder (M10-T07)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode, call_or_exit
from docsearch.common.logging import close_logging, log_file_name, setup_logging
from docsearch.common.paths import CONFIG_FILE_NAME, LOGS_DIR_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.index.db import IndexDatabaseError
from docsearch.services.diagnostics import describe_root
from docsearch_testkit.pdf_gen import generate_set_a


def _log(data_dir: Path) -> str:
    close_logging()
    return (data_dir / LOGS_DIR_NAME / log_file_name(date.today())).read_text(encoding="utf-8")


def test_index_without_verbose_logs_start_folders_and_totals(
    runner: CliRunner, isolated_data_dir: Path, tmp_path: Path
) -> None:
    docs = tmp_path / "HD"
    generate_set_a(docs / "Vung A" / "sub", count=2)
    missing = tmp_path / "gone"
    write_settings(Settings(roots=(docs, missing)), isolated_data_dir / CONFIG_FILE_NAME)

    result = runner.invoke(app, ["index"])

    assert result.exit_code == ExitCode.OK
    text = _log(isolated_data_dir)
    assert "command: index" in text
    assert "cli started: DocSearch" in text
    assert f"source folder: {docs} (ok)" in text
    assert f"source folder: {missing} (missing" in text
    assert f"folder checked: {docs} (2 changes)" in text
    assert "run manual finished: 2 folder(s), new 2," in text


def test_search_words_are_not_logged(runner: CliRunner, isolated_data_dir: Path) -> None:
    runner.invoke(app, ["search", "secret-query-words"])

    assert "secret-query-words" not in _log(isolated_data_dir)


def test_command_error_is_logged_with_its_cause(tmp_path: Path) -> None:
    setup_logging(tmp_path)

    def fail() -> None:
        try:
            raise ValueError("UNIQUE constraint failed: files.path")
        except ValueError as exc:
            raise IndexDatabaseError("file cannot be added", path=Path("a.pdf")) from exc

    with pytest.raises(typer.Exit):
        call_or_exit(fail)
    close_logging()

    text = (tmp_path / log_file_name(date.today())).read_text(encoding="utf-8")
    assert "ERROR docsearch.cli: command failed: file cannot be added (a.pdf)" in text
    assert "UNIQUE constraint failed: files.path" in text


def test_describe_root_names_a_file_as_not_a_folder(tmp_path: Path) -> None:
    file = tmp_path / "x.pdf"
    file.write_bytes(b"")

    assert describe_root(file) == "not a folder"
    assert describe_root(tmp_path) == "ok"


def test_a_folder_without_documents_is_named_in_the_log(
    runner: CliRunner, isolated_data_dir: Path, tmp_path: Path
) -> None:
    # M10-T08: "0 files" must say why, not stay silent.
    empty = tmp_path / "HD"
    (empty / "Vung B").mkdir(parents=True)
    (empty / "Vung B" / "notes.txt").write_text("not a document", encoding="utf-8")

    result = runner.invoke(app, ["index", str(empty)])

    assert result.exit_code == ExitCode.OK
    text = _log(isolated_data_dir)
    assert f"WARNING docsearch.indexing: no file found in folder: {empty}" in text
    assert "hidden folders are skipped" in text
