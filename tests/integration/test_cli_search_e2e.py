"""End to end: generated PDFs, ``index``, ``search``, ``open 1`` through the root app (M2-T11).

Only the viewer is faked. Everything else (scanning, extraction, indexing, FTS search, the
results cache) runs for real on synthetic files in a temporary folder.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import CONFIG_FILE_NAME, ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch_testkit.pdf_gen import generate_set_a
from tests.unit.cli._support import FakeOpener, install_fake_opener

ENV_CONFIG = "DOCSEARCH_CONFIG"
DOC_COUNT = 3
PHRASE = "bang chu cai"


@pytest.fixture(autouse=True)
def isolated_app_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep the index, cache and config in a temporary folder, never the real app data."""
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    return data_dir


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def opener(monkeypatch: pytest.MonkeyPatch) -> FakeOpener:
    return install_fake_opener(monkeypatch)


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    folder = tmp_path / "Tài liệu"
    generate_set_a(folder, count=DOC_COUNT)
    return folder


def test_index_search_open_round_trip(runner: CliRunner, docs: Path, opener: FakeOpener) -> None:
    indexed = runner.invoke(app, ["--json", "index", str(docs)])
    searched = runner.invoke(app, ["--json", "search", "--no-group", PHRASE])
    opened = runner.invoke(app, ["open", "1"])

    assert indexed.exit_code == ExitCode.OK
    assert json.loads(indexed.stdout)["new"] == DOC_COUNT
    assert searched.exit_code == ExitCode.OK
    payload = json.loads(searched.stdout)
    assert payload["total"] >= DOC_COUNT
    first = payload["hits"][0]
    assert first["number"] == 1
    assert docs in Path(first["path"]).parents
    assert opened.exit_code == ExitCode.OK
    assert len(opener.opened) == 1
    opened_path, opened_page = opener.opened[0]
    assert opened_path == Path(first["path"])
    assert opened_page == first["unit_number"]
    assert opened_path.is_file()


def test_text_output_of_a_real_search(runner: CliRunner, docs: Path) -> None:
    runner.invoke(app, ["index", str(docs)])

    result = runner.invoke(app, ["search", "--no-group", PHRASE])

    assert result.exit_code == ExitCode.OK
    assert re.search(
        r"^Found \d+ results? in \d+\.\d{2} s  \(searched \d+ files, \d+ pages\)$",
        result.stdout,
        re.MULTILINE,
    )
    assert str(docs) in result.stdout
    assert "Open: docsearch open 1" in result.stdout
    assert "[OCR" not in result.stdout


def test_moved_file_gives_the_index_hint(runner: CliRunner, docs: Path, opener: FakeOpener) -> None:
    runner.invoke(app, ["index", str(docs)])
    searched = json.loads(runner.invoke(app, ["--json", "search", "--no-group", PHRASE]).stdout)
    target = Path(searched["hits"][0]["path"])
    target.rename(target.with_name("ben kia.pdf"))

    result = runner.invoke(app, ["open", "1"])

    assert result.exit_code == ExitCode.FAILURE
    assert "moved or deleted - run docsearch index" in result.stderr
    assert opener.opened == []


def test_index_roots_come_from_the_config_when_no_argument(
    runner: CliRunner, docs: Path, tmp_path: Path
) -> None:
    config = tmp_path / "cfg" / CONFIG_FILE_NAME
    config.parent.mkdir()
    write_settings(Settings(roots=(docs,)), config)

    result = runner.invoke(app, ["--json", "--config", str(config), "index"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout)["new"] == DOC_COUNT
