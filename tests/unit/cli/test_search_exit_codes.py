"""Exit codes of ``docsearch search`` (M11-T06, D-083): 0 found, 5 nothing found, 2 usage.

Each run uses the synthetic index of ``seed_default_index``. Nothing found exits 5 after the
output is printed, so ``--json`` stdout still holds the complete document.
"""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import app_data_dir
from tests.unit.cli._support import install_fake_opener, seed_default_index

NOTHING = "khong co tu nay"


@pytest.fixture(autouse=True)
def fake_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    """Search never opens a viewer; the fake keeps the container away from the real one."""
    install_fake_opener(monkeypatch)


@pytest.mark.parametrize(
    "args",
    [
        ["search", "--no-group", "hop dong"],
        ["search", "hop dong"],
        ["search", "--type", "pdf"],
        ["--json", "search", "--no-group", "hop dong"],
    ],
    ids=["pages", "files", "browse", "pages-json"],
)
def test_found_exits_0(runner: CliRunner, args: list[str]) -> None:
    seed_default_index()

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.OK


@pytest.mark.parametrize(
    "args",
    [
        ["search", "--no-group", NOTHING],
        ["search", NOTHING],
        ["search", "year:1999"],
    ],
    ids=["pages", "files", "browse"],
)
def test_nothing_found_exits_5(runner: CliRunner, args: list[str]) -> None:
    seed_default_index()

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.NO_RESULTS
    assert result.stderr == ""


@pytest.mark.parametrize(
    ("args", "view", "view_key", "text"),
    [
        (["--json", "search", "--no-group", NOTHING], "pages", "hits", NOTHING),
        (["--json", "search", NOTHING], "files", "files", NOTHING),
        (["--json", "search", "year:1999"], "browse", "files", "year:1999"),
    ],
    ids=["pages", "files", "browse"],
)
def test_nothing_found_json_is_complete_and_exits_5(
    runner: CliRunner, args: list[str], view: str, view_key: str, text: str
) -> None:
    seed_default_index()

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.NO_RESULTS
    payload = json.loads(result.stdout)
    assert payload["schema_version"] == 1
    assert payload["view"] == view
    assert payload["query"]["text"] == text
    assert payload[view_key] == []
    assert payload["total" if view == "pages" else "total_files"] == 0


def test_nothing_found_on_an_empty_index_exits_5(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--json", "search", "--no-group", NOTHING])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert json.loads(result.stdout)["total"] == 0


@pytest.mark.parametrize(
    "args",
    [
        ["search", "--no-group", "hop dong", "--match", "bogus"],
        ["search", "hop dong", "--match", "bogus"],
        ["search", "--no-group", "hop dong", "--exact", "--fuzzy"],
        ["search", "--no-group", "hopdong", "--match", "contains", "--exact"],
        ["search", "--type", "pdf", "--match", "any"],
    ],
    ids=["pages-match", "files-match", "exact-fuzzy", "contains-exact", "browse-match"],
)
def test_bad_query_or_option_exits_2(runner: CliRunner, args: list[str]) -> None:
    seed_default_index()

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.USAGE


@pytest.mark.parametrize(
    "args",
    [
        ["search"],
        ["search", "--no-group", "   "],
        ["search", "   "],
    ],
    ids=["no-args", "pages-blank", "files-blank"],
)
def test_empty_query_and_no_filter_exits_2(runner: CliRunner, args: list[str]) -> None:
    seed_default_index()

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.USAGE
    assert "nothing to search for" in result.stderr


def test_page_beyond_the_end_with_results_exits_0(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong", "--page", "9"])

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert payload["total"] > 0
    assert payload["hits"] == []


def test_unreadable_index_exits_1(runner: CliRunner) -> None:
    folder = app_data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.db").write_bytes(b"not a database at all")

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.FAILURE
    assert result.stderr.startswith("error: ")
