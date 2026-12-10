"""``docsearch search`` grouped by file, end to end through the root app (M8-T11).

The index is seeded with synthetic files whose paths are real (empty) files in a temporary
folder, so ``open N`` can check that the file still exists. Only the viewer is faked.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR, app_data_dir
from docsearch.domain.enums import FileKind
from tests.unit.cli._support import FakeOpener, install_fake_opener
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PHRASE = "hop dong"
HEADER = re.compile(
    r"^Found \d+ files? \(\d+ pages?\) in \d+\.\d{2} s  \(searched \d+ files, \d+ pages\)$",
    re.MULTILINE,
)


@pytest.fixture(autouse=True)
def isolated_app_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep the index and cache in a temporary folder, never the real app data."""
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    return data_dir


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def opener(monkeypatch: pytest.MonkeyPatch) -> FakeOpener:
    return install_fake_opener(monkeypatch)


@pytest.fixture
def seeded(tmp_path: Path) -> dict[str, Path]:
    """File A matches on pages 25 and 27; file B on page 2. Both exist on disk."""
    folder = tmp_path / "Tai lieu"
    paths = {"a": folder / "2021" / "A_nhieu_trang.pdf", "b": folder / "2024" / "B_thue.pdf"}
    for path in paths.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic")
    conn = open_index(app_data_dir())
    add_file(
        conn,
        paths["a"],
        kind=FileKind.PDF,
        mtime_ns=local_ns(2021, 5, 5),
        pages=[
            make_page(1, "Trang dau"),
            make_page(25, "hop dong so mot"),
            make_page(27, "hop dong hop dong ky"),
        ],
    )
    add_file(
        conn,
        paths["b"],
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(2, "ben A thue nha theo hop dong")],
    )
    conn.close()
    return paths


def _grouped_json(runner: CliRunner) -> dict[str, object]:
    result = runner.invoke(app, ["--json", "search", PHRASE])
    assert result.exit_code == ExitCode.OK
    payload: dict[str, object] = json.loads(result.stdout)
    return payload


def test_grouped_text_lists_a_file_once_with_its_pages(
    runner: CliRunner, seeded: dict[str, Path]
) -> None:
    result = runner.invoke(app, ["search", PHRASE])

    assert result.exit_code == ExitCode.OK
    assert HEADER.search(result.stdout)
    assert result.stdout.count(seeded["a"].name) == 1
    assert re.search(r"2 matches .+ pages 25, 27$", result.stdout, re.MULTILINE)
    assert "    page 25  ..." in result.stdout
    assert "    page 27  ..." in result.stdout
    assert "Open: docsearch open 1" in result.stdout


def test_no_group_keeps_one_entry_per_page(runner: CliRunner, seeded: dict[str, Path]) -> None:
    result = runner.invoke(app, ["search", "--no-group", PHRASE])

    assert result.exit_code == ExitCode.OK
    assert re.search(r"^Found \d+ results? in ", result.stdout, re.MULTILINE)
    assert result.stdout.count(seeded["a"].name) == 2
    assert "matches · " not in result.stdout


def test_grouped_json_has_one_entry_per_file(runner: CliRunner, seeded: dict[str, Path]) -> None:
    payload = _grouped_json(runner)

    assert set(payload) == {
        "schema_version",
        "view",
        "query",
        "total_files",
        "total_hits",
        "page",
        "page_size",
        "elapsed_seconds",
        "searched_files",
        "searched_pages",
        "files",
    }
    assert payload["total_files"] == 2
    assert payload["total_hits"] == 3
    files = payload["files"]
    assert isinstance(files, list)
    assert [entry["number"] for entry in files] == [1, 2]
    by_path = {entry["path"]: entry for entry in files}
    entry_a = by_path[str(seeded["a"])]
    assert entry_a["hit_count"] == 2
    assert entry_a["units"] == [25, 27]
    assert entry_a["best_unit"] in (25, 27)
    assert entry_a["kind"] == "pdf"
    hits = entry_a["hits"]
    assert [hit["unit_number"] for hit in hits] == [25, 27]
    assert all("number" not in hit for hit in hits)
    assert {"snippet", "highlights", "score", "source", "ocr_confidence"} <= set(hits[0])


def test_open_n_after_a_grouped_search_opens_the_best_unit_of_file_n(
    runner: CliRunner, seeded: dict[str, Path], opener: FakeOpener
) -> None:
    files = _grouped_json(runner)["files"]
    assert isinstance(files, list)
    second = files[1]

    result = runner.invoke(app, ["open", "2"])

    assert result.exit_code == ExitCode.OK
    assert opener.opened == [(Path(str(second["path"])), int(second["best_unit"]))]
