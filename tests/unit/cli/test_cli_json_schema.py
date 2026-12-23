"""The ``--json`` output of search and status matches docs/cli-json.md (M11-T06).

The documented field lists are read from the Markdown tables of ``docs/cli-json.md``, so the
page is the single source: a key added to the program but not to the page fails here.
All names and text are invented (seed_default_index).
"""

from __future__ import annotations

import json
import re
from pathlib import Path, PureWindowsPath
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.services.indexing import open_default_index
from tests.support.contract_index import index_contracts
from tests.support.invoice_index import index_dataset
from tests.unit.cli._support import install_fake_opener, seed_default_index

DOC = Path(__file__).resolve().parents[3] / "docs" / "cli-json.md"
MATCH_TYPES = ("all", "any", "phrase", "prefix", "contains")
QUERY = "hop"
NULL_SUFFIX = " or null"
# The pages view numbers its hits across pages; the files view's hits are the Hit keys only.
PAGE_HIT_EXTRA: dict[str, str] = {"number": "integer"}


@pytest.fixture(autouse=True)
def fake_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    """Search never opens a viewer; the fake keeps the container away from the real one."""
    install_fake_opener(monkeypatch)


def documented_fields(heading: str) -> dict[str, str]:
    """``{field: type}`` of the Markdown table that follows ``### heading`` in the doc."""
    lines = DOC.read_text(encoding="utf-8").splitlines()
    start = lines.index(f"### {heading}")
    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif rows:
            break
    assert rows, f"no table under the heading {heading!r}"
    assert rows[0] == ["Field", "Type", "Meaning"], f"bad header under {heading!r}"
    body = [row for row in rows[1:] if not set("".join(row)) <= set("-: ")]
    return {row[0].strip("`"): row[1] for row in body}


def _is_type(value: object, name: str) -> bool:
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    raise AssertionError(f"the doc uses an unknown type: {name}")


def value_matches(value: object, documented: str) -> bool:
    """True when ``value`` has the documented type; ``or null`` also allows ``None``."""
    if value is None:
        return documented.endswith(NULL_SUFFIX)
    return _is_type(value, documented.removesuffix(NULL_SUFFIX))


def assert_shape(data: Any, heading: str, extra: dict[str, str] | None = None) -> None:
    """The object has exactly the documented keys, each with the documented type."""
    documented = {**documented_fields(heading), **(extra or {})}
    assert isinstance(data, dict), f"{heading}: not an object"
    assert set(data) == set(documented), f"{heading}: keys {sorted(data)} != {sorted(documented)}"
    for field, doc_type in documented.items():
        assert value_matches(data[field], doc_type), f"{heading}.{field}={data[field]!r}"


def assert_search_top(payload: dict[str, Any], view: str, heading: str) -> None:
    assert payload["view"] == view
    assert_shape(payload, heading)
    assert_shape(payload["query"], "Query")


def assert_hits(hits: list[Any], *, extra: dict[str, str] | None = None) -> None:
    for hit in hits:
        assert_shape(hit, "Hit", extra)
        assert hit["file_name"] == PureWindowsPath(hit["path"]).name
        assert hit["folder"] == str(PureWindowsPath(hit["path"]).parent)


def assert_file_entries(files: list[Any]) -> None:
    for entry in files:
        assert_shape(entry, "File entry")
        assert entry["file_name"] == PureWindowsPath(entry["path"]).name
        assert entry["folder"] == str(PureWindowsPath(entry["path"]).parent)
        assert_hits(entry["hits"])


def assert_browse_files(files: list[Any]) -> None:
    for entry in files:
        assert_shape(entry, "Browse file")
        assert entry["file_name"] == PureWindowsPath(entry["path"]).name
        assert entry["folder"] == str(PureWindowsPath(entry["path"]).parent)


def test_doc_lists_exit_codes() -> None:
    text = DOC.read_text(encoding="utf-8")
    for code in ExitCode:
        assert re.search(rf"^\|\s*{int(code)}\s*\|", text, re.MULTILINE), code.name


@pytest.mark.parametrize("match", MATCH_TYPES)
@pytest.mark.parametrize("grouped", [False, True], ids=["no-group", "grouped"])
def test_search_json_matches_the_doc(runner: CliRunner, match: str, grouped: bool) -> None:
    seed_default_index()
    args = ["--json", "search", QUERY, "--match", match]
    if not grouped:
        args.insert(2, "--no-group")

    result = runner.invoke(app, args)

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert payload["query"]["match"] == match
    assert payload["query"]["text"] == QUERY
    if grouped:
        assert_search_top(payload, "files", "Search: files view")
        assert payload["files"]
        assert_file_entries(payload["files"])
    else:
        assert_search_top(payload, "pages", "Search: pages view")
        assert payload["hits"]
        assert_hits(payload["hits"], extra=PAGE_HIT_EXTRA)


def test_browse_json_matches_the_doc(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--type", "pdf"])

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert_search_top(payload, "browse", "Search: browse view")
    assert payload["files"]
    assert_browse_files(payload["files"])


@pytest.mark.parametrize("grouped", [False, True], ids=["no-group", "grouped"])
def test_no_snippets_json_matches_the_doc(runner: CliRunner, grouped: bool) -> None:
    seed_default_index()
    args = ["--json", "search", QUERY, "--no-snippets"]
    if not grouped:
        args.insert(2, "--no-group")

    payload = json.loads(runner.invoke(app, args).stdout)

    assert payload["query"]["snippets"] is False
    hits = (
        [hit for entry in payload["files"] for hit in entry["hits"]] if grouped else payload["hits"]
    )
    assert hits
    for hit in hits:
        assert hit["snippet"] is None
        assert hit["highlights"] == []
    if grouped:
        assert_file_entries(payload["files"])
    else:
        assert_hits(payload["hits"], extra=PAGE_HIT_EXTRA)


def test_status_json_matches_the_doc(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "status"])

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert_shape(payload, "Status")
    assert_shape(payload["ocr"], "Status: ocr")
    assert payload["indexed"] is True
    assert payload["pages"] == 4


SEEDED_MODIFIED: dict[str, str] = {
    "HD_thue_nha_Q7.pdf": "2024-02-01",
    "scan_hop_dong.pdf": "2022-03-03",
    "Mau_hop_dong.docx": "2023-07-01",
}


def assert_modified_is_the_file_date(items: list[dict[str, Any]]) -> None:
    """Every hit or file entry carries the seeded modified day of its own file."""
    for item in items:
        name = item["file_name"]
        assert name in SEEDED_MODIFIED, f"unexpected file in the seeded index: {name}"
        assert item["modified"] == SEEDED_MODIFIED[name], f"{name}: modified={item['modified']}"


def test_modified_is_the_file_date(runner: CliRunner) -> None:
    seed_default_index()

    pages = json.loads(runner.invoke(app, ["--json", "search", QUERY, "--no-group"]).stdout)
    files = json.loads(runner.invoke(app, ["--json", "search", QUERY]).stdout)

    assert pages["hits"], "the pages view has no hits to check"
    assert_modified_is_the_file_date(pages["hits"])
    assert files["files"], "the files view has no file entries to check"
    assert_modified_is_the_file_date(files["files"])
    file_hits = [hit for entry in files["files"] for hit in entry["hits"]]
    assert file_hits, "the files view has no hits to check"
    assert_modified_is_the_file_date(file_hits)


def test_invoices_json_matches_the_doc(runner: CliRunner, tmp_path: Path) -> None:
    index_dataset(tmp_path / "docs", open_default_index)

    listed = runner.invoke(app, ["--json", "invoices", "list"])
    assert listed.exit_code == ExitCode.OK
    payload = json.loads(listed.stdout)
    assert payload["total"] > 0, "the synthetic set has invoices"
    assert_shape(payload, "Invoices: list")
    assert_shape(payload["query"], "Invoice query")
    for row in payload["invoices"]:
        assert_shape(row, "Invoice row")
    assert payload["totals"]
    for totals in payload["totals"]:
        assert_shape(totals, "Invoice totals")

    flagged = json.loads(runner.invoke(app, ["--json", "invoices", "list", "--flagged"]).stdout)
    assert flagged["invoices"], "the synthetic set has broken invoices"
    detail = json.loads(
        runner.invoke(app, ["--json", "invoices", "show", str(flagged["invoices"][0]["id"])]).stdout
    )
    assert_shape(detail, "Invoice detail")
    assert detail["flag_details"], "a broken invoice carries its failed checks"
    for line in detail["lines"]:
        assert_shape(line, "Invoice line")
    for rate in detail["rates"]:
        assert_shape(rate, "Invoice rate")
    for flag in detail["flag_details"]:
        assert_shape(flag, "Invoice flag")

    exported = runner.invoke(app, ["--json", "invoices", "export", str(tmp_path / "all.xlsx")])
    assert exported.exit_code == ExitCode.OK
    assert_shape(json.loads(exported.stdout), "Invoices: export")


def test_contracts_json_matches_the_doc(runner: CliRunner, tmp_path: Path) -> None:
    index_contracts(tmp_path / "docs", open_default_index)

    listed = runner.invoke(app, ["--json", "contracts", "list"])
    assert listed.exit_code == ExitCode.OK
    payload = json.loads(listed.stdout)
    assert payload["total"] > 0, "the synthetic set has contracts"
    assert_shape(payload, "Contracts: list")
    assert_shape(payload["query"], "Contract query")
    for row in payload["contracts"]:
        assert_shape(row, "Contract row")
    assert payload["totals"]
    for totals in payload["totals"]:
        assert_shape(totals, "Contract totals")

    first = payload["contracts"][0]["id"]
    detail = json.loads(runner.invoke(app, ["--json", "contracts", "show", str(first)]).stdout)
    assert_shape(detail, "Contract detail")
    assert detail["fields"], "a contract carries its fields"
    for field in detail["fields"]:
        assert_shape(field, "Contract field")

    exported = runner.invoke(
        app, ["--json", "contracts", "export", str(tmp_path / "contracts.xlsx")]
    )
    assert exported.exit_code == ExitCode.OK
    assert_shape(json.loads(exported.stdout), "Contracts: export")


def test_fields_json_matches_the_doc(runner: CliRunner, tmp_path: Path) -> None:
    index_contracts(tmp_path / "docs", open_default_index)
    first = json.loads(runner.invoke(app, ["--json", "contracts", "list"]).stdout)["contracts"][0]
    detail = json.loads(
        runner.invoke(app, ["--json", "contracts", "show", str(first["id"])]).stdout
    )
    field = detail["fields"][0]
    answered = runner.invoke(
        app,
        [
            "--json",
            "fields",
            "confirm",
            str(first["id"]),
            field["name"],
            "--position",
            str(field["index"] + 1),
        ],
    )
    assert answered.exit_code == ExitCode.OK
    payload = json.loads(answered.stdout)
    assert_shape(payload, "Fields: answer")
    assert_shape(payload["field"], "Contract field")
    assert payload["field"]["state"] == "confirmed"
