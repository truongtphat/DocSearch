"""``docsearch open N`` through the root app, after a search on a seeded index (M2-T11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import app_data_dir
from docsearch.search.results_cache import CACHE_FILE_NAME
from tests.unit.cli._support import FakeOpener, install_fake_opener


@pytest.fixture
def opener(monkeypatch: pytest.MonkeyPatch) -> FakeOpener:
    """The fake viewer every open test records into."""
    return install_fake_opener(monkeypatch)


@pytest.fixture
def real_pdf(tmp_path: Path) -> Path:
    """A file that exists on disk, so ``open`` finds it (the content is not read)."""
    path = tmp_path / "Tài liệu" / "HD thuê nhà.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"%PDF-1.4 synthetic")
    return path


def _write_last_results(hit_path: Path, page: int = 2) -> None:
    """Save one hit as the last search would (hit 1 points at ``hit_path``)."""
    cache = app_data_dir() / CACHE_FILE_NAME
    cache.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "hits": [{"number": 1, "path": str(hit_path), "page": page}]}
    cache.write_text(json.dumps(payload), encoding="utf-8")


def test_open_help_mentions_the_folder_option(runner: CliRunner) -> None:
    result = runner.invoke(app, ["open", "--help"])

    assert result.exit_code == ExitCode.OK
    assert "--folder" in result.stdout


def test_open_without_a_search_is_a_usage_error(runner: CliRunner, opener: FakeOpener) -> None:
    result = runner.invoke(app, ["open", "1"])

    assert result.exit_code == ExitCode.USAGE
    assert "run docsearch search first" in result.stderr
    assert opener.opened == []


def test_open_zero_is_rejected_by_the_parser(runner: CliRunner) -> None:
    result = runner.invoke(app, ["open", "0"])

    assert result.exit_code == ExitCode.USAGE


def test_open_unknown_number_is_a_usage_error(
    runner: CliRunner, opener: FakeOpener, real_pdf: Path
) -> None:
    _write_last_results(real_pdf)

    result = runner.invoke(app, ["open", "7"])

    assert result.exit_code == ExitCode.USAGE
    assert "no result 7" in result.stderr
    assert opener.opened == []


def test_open_hands_the_file_and_page_to_the_viewer(
    runner: CliRunner, opener: FakeOpener, real_pdf: Path
) -> None:
    _write_last_results(real_pdf)

    result = runner.invoke(app, ["open", "1"])

    assert result.exit_code == ExitCode.OK
    assert opener.opened == [(real_pdf, 2)]
    assert "opened" in result.stderr
    assert result.stdout == ""


def test_open_json_reports_what_was_opened(
    runner: CliRunner, opener: FakeOpener, real_pdf: Path
) -> None:
    _write_last_results(real_pdf)

    result = runner.invoke(app, ["--json", "open", "1"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout) == {"path": str(real_pdf), "page": 2, "viewer": "fake"}


def test_open_folder_selects_the_file_in_explorer(
    runner: CliRunner, opener: FakeOpener, real_pdf: Path
) -> None:
    _write_last_results(real_pdf)

    result = runner.invoke(app, ["open", "1", "--folder"])

    assert result.exit_code == ExitCode.OK
    assert opener.shown == [real_pdf]
    assert opener.opened == []


def test_missing_file_says_to_run_index(
    runner: CliRunner, opener: FakeOpener, tmp_path: Path
) -> None:
    gone = tmp_path / "moved away.pdf"
    _write_last_results(gone)

    result = runner.invoke(app, ["open", "1"])

    assert result.exit_code == ExitCode.FAILURE
    assert "moved or deleted - run docsearch index" in result.stderr
    assert opener.opened == []
