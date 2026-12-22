"""``docsearch config remove-folder PATH [--yes]`` through the real root app (M14-T24).

Every refusal leaves the config file and the index as they were. The index is the isolated one
of the test run; the config is a file in ``tmp_path``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands import config_remove_cmd
from docsearch.cli.output import ExitCode
from docsearch.common.paths import db_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.index.migrate import open_migrated_index
from docsearch.services.folder_removal import FolderRemovalService
from tests.unit.services.removal_support import add_file, add_root, fixed_clock, fts_hits, snapshot


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "docs" / "A", tmp_path / "docs" / "B"


@pytest.fixture
def config_file(tmp_path: Path, folders: tuple[Path, Path]) -> Path:
    target = tmp_path / "custom.toml"
    write_settings(Settings(roots=folders), target)
    return target


@pytest.fixture
def seeded_index(folders: tuple[Path, Path]) -> None:
    conn = open_migrated_index(db_path())
    try:
        add_file(conn, add_root(conn, folders[0]), folders[0] / "one.pdf", text="zebra")
        add_file(
            conn, add_root(conn, folders[0] / "sub"), folders[0] / "sub" / "two.pdf", text="zebra"
        )
        add_file(conn, add_root(conn, folders[1]), folders[1] / "keep.pdf", text="zebra")
    finally:
        conn.close()


def _index_snapshot() -> dict[str, list[tuple[object, ...]]]:
    conn = open_migrated_index(db_path())
    try:
        return snapshot(conn)
    finally:
        conn.close()


def _roots(config_file: Path) -> tuple[Path, ...]:
    return load_settings(config_file).roots


def test_yes_removes_the_folder_from_config_and_index(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path], seeded_index: None
) -> None:
    result = runner.invoke(
        app, ["--config", str(config_file), "config", "remove-folder", str(folders[0]), "--yes"]
    )

    assert result.exit_code == ExitCode.OK
    assert _roots(config_file) == (folders[1],)
    conn = open_migrated_index(db_path())
    try:
        assert fts_hits(conn, "zebra") == 1
    finally:
        conn.close()
    assert "2 document(s)" in result.stderr


def test_json_with_yes_prints_the_folder_and_the_count(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path], seeded_index: None
) -> None:
    result = runner.invoke(
        app,
        [
            "--json",
            "--config",
            str(config_file),
            "config",
            "remove-folder",
            str(folders[0]),
            "--yes",
        ],
    )

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert payload == {"folder": folders[0].as_posix(), "files": 2}


def test_json_without_yes_is_a_usage_error_and_changes_nothing(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path], seeded_index: None
) -> None:
    config_before = config_file.read_bytes()
    before = _index_snapshot()

    result = runner.invoke(
        app, ["--json", "--config", str(config_file), "config", "remove-folder", str(folders[0])]
    )

    assert result.exit_code == ExitCode.USAGE
    assert config_file.read_bytes() == config_before
    assert _index_snapshot() == before


def test_asking_first_and_answering_no_changes_nothing(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path], seeded_index: None
) -> None:
    config_before = config_file.read_bytes()
    before = _index_snapshot()

    result = runner.invoke(
        app,
        ["--config", str(config_file), "config", "remove-folder", str(folders[0])],
        input="n\n",
    )

    assert result.exit_code == ExitCode.OK
    assert "nothing was removed" in result.stderr
    assert config_file.read_bytes() == config_before
    assert _index_snapshot() == before


def test_asking_first_and_answering_yes_removes_it(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path], seeded_index: None
) -> None:
    result = runner.invoke(
        app,
        ["--config", str(config_file), "config", "remove-folder", str(folders[0])],
        input="y\n",
    )

    assert result.exit_code == ExitCode.OK
    assert _roots(config_file) == (folders[1],)


def test_a_path_that_is_not_watched_is_a_usage_error(
    runner: CliRunner,
    config_file: Path,
    folders: tuple[Path, Path],
    seeded_index: None,
    tmp_path: Path,
) -> None:
    config_before = config_file.read_bytes()
    before = _index_snapshot()

    result = runner.invoke(
        app,
        ["--config", str(config_file), "config", "remove-folder", str(tmp_path / "AB"), "--yes"],
    )

    assert result.exit_code == ExitCode.USAGE
    assert config_file.read_bytes() == config_before
    assert _index_snapshot() == before


def test_a_running_indexer_refuses_before_the_config_is_written(
    runner: CliRunner,
    config_file: Path,
    folders: tuple[Path, Path],
    seeded_index: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config_remove_cmd, "indexer_is_running", lambda: True)
    config_before = config_file.read_bytes()
    before = _index_snapshot()

    result = runner.invoke(
        app, ["--config", str(config_file), "config", "remove-folder", str(folders[0]), "--yes"]
    )

    assert result.exit_code == ExitCode.FAILURE
    assert "the DocSearch app is indexing now" in result.stderr
    assert config_file.read_bytes() == config_before
    assert _index_snapshot() == before


def test_without_an_index_the_config_is_written_and_nothing_is_created(
    runner: CliRunner, config_file: Path, folders: tuple[Path, Path]
) -> None:
    result = runner.invoke(
        app, ["--config", str(config_file), "config", "remove-folder", str(folders[0]), "--yes"]
    )

    assert result.exit_code == ExitCode.OK
    assert _roots(config_file) == (folders[1],)
    assert not db_path().exists()


def test_the_cli_leaves_the_same_index_rows_as_the_service(
    runner: CliRunner,
    config_file: Path,
    folders: tuple[Path, Path],
    seeded_index: None,
    tmp_path: Path,
) -> None:
    """The same seeded index, removed by the service directly, has the same rows (M14-T24)."""
    other = open_migrated_index(tmp_path / "service.db")
    try:
        add_file(other, add_root(other, folders[0]), folders[0] / "one.pdf", text="zebra")
        add_file(
            other, add_root(other, folders[0] / "sub"), folders[0] / "sub" / "two.pdf", text="zebra"
        )
        add_file(other, add_root(other, folders[1]), folders[1] / "keep.pdf", text="zebra")
        FolderRemovalService(
            connect=lambda: open_migrated_index(tmp_path / "service.db"),
            index_exists=lambda: True,
            clock=fixed_clock,
            copies=_NoCopies(),
            preview=_NoPreview(),
        ).remove((folders[0],), (folders[1],))
    finally:
        other.close()

    result = runner.invoke(
        app, ["--config", str(config_file), "config", "remove-folder", str(folders[0]), "--yes"]
    )

    assert result.exit_code == ExitCode.OK
    assert _index_snapshot() == _snapshot_of(tmp_path / "service.db")


class _NoCopies:
    def prune_orphans(self) -> int:
        return 0


class _NoPreview:
    def forget(self, path: Path) -> None:
        """Nothing is cached in this test."""


def _snapshot_of(path: Path) -> dict[str, list[tuple[object, ...]]]:
    conn = open_migrated_index(path)
    try:
        return snapshot(conn)
    finally:
        conn.close()
