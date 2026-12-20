"""``docsearch search``: the "Searching for" line and the explanation in JSON (M14-T07)."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.config.settings import Settings
from docsearch.domain.search_explain import explanation_to_dict
from docsearch.services.search import SearchService
from tests.unit.cli._support import install_fake_opener, seed_default_index

SEARCHING = "Searching for: "
OLD_TOP_KEYS = {
    "schema_version",
    "view",
    "query",
    "total",
    "page",
    "page_size",
    "elapsed_seconds",
    "searched_files",
    "searched_pages",
    "hits",
}
OLD_HIT_KEYS = {
    "number",
    "path",
    "file_name",
    "folder",
    "modified",
    "kind",
    "unit_label",
    "unit_number",
    "snippet",
    "highlights",
    "source",
    "ocr_confidence",
    "score",
}


@pytest.fixture(autouse=True)
def fake_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    """Search never opens a viewer; the fake keeps the container away from the real one."""
    install_fake_opener(monkeypatch)


def _lines_with(text: str, prefix: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(prefix)]


def test_plain_output_has_one_searching_for_line_before_the_results(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.OK
    assert _lines_with(result.stdout, SEARCHING) == [SEARCHING + "hop dong"]
    lines = result.stdout.splitlines()
    assert lines[1].startswith(SEARCHING)
    assert lines[2] == ""
    assert lines[3].lstrip().startswith("1. ")


def test_plain_output_shows_accent_less_forms_and_groups(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hợp đồng 1.500.000"])

    line = _lines_with(result.stdout, SEARCHING)[0]
    assert line.startswith(SEARCHING + "hợp đồng (also without accents: hop, dong)")
    assert line.endswith("amount 1.500.000")


def test_browse_prints_no_searching_for_line(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--type", "pdf"])

    assert _lines_with(result.stdout, SEARCHING) == []


def test_json_has_the_explanation_and_the_kinds_with_old_keys_kept(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong"])

    payload = json.loads(result.stdout)
    assert set(payload) == OLD_TOP_KEYS
    assert payload["query"]["explanation"] == explanation_to_dict(
        SearchService(Settings()).explain("hop dong")
    )
    kinds = [hit["highlight_kinds"] for hit in payload["hits"]]
    assert ["normalized"] in kinds
    assert ["exact"] in kinds  # the scanned page says "Hop dong": the same letters, other case
    for hit in payload["hits"]:
        assert set(hit) == OLD_HIT_KEYS | {"highlight_kinds"}


def test_json_kinds_equal_the_service_kinds_for_the_same_search(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hợp đồng"])

    payload = json.loads(result.stdout)
    service_hits = SearchService(Settings()).search("hợp đồng").hits
    assert len(payload["hits"]) == len(service_hits)
    for item, hit in zip(payload["hits"], service_hits, strict=True):
        assert item["highlight_kinds"] == [str(kind) for kind in hit.highlight_kinds]
    kinds = [hit.get("highlight_kinds") for hit in payload["hits"]]
    assert ["exact"] in kinds  # the typed accents are on the page
    assert ["normalized"] in kinds  # the scanned page has no accents


def test_grouped_json_has_the_explanation(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "hop dong"])

    payload = json.loads(result.stdout)
    assert payload["view"] == "files"
    assert payload["query"]["explanation"] == explanation_to_dict(
        SearchService(Settings()).explain("hop dong")
    )


def test_browse_json_has_no_explanation(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--type", "pdf"])

    payload = json.loads(result.stdout)
    assert result.exit_code == ExitCode.OK
    assert payload["query"]["explanation"] is None
    assert "explanation" not in payload
