"""The ``get_invoices`` tool (M13-T16): schema checks, the access split, paging and CLI parity.

The synthetic e-invoice set is indexed once into a data folder of its own, so the CLI and the tool
read the same index. Expected values come from the truth sidecars and from the CLI's own JSON,
never from the code under test.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

import pytest
from typer.testing import CliRunner

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolRegistry, ToolResult
from docsearch.agent_tools.invoices_tool import InvoicesTool
from docsearch.agent_tools.shaping import DETAIL_KEYS
from docsearch.cli.app import app
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.agent import AgentAccess
from docsearch.index.db import IndexConnection
from docsearch.services.indexing import open_default_index
from docsearch.services.invoices import InvoiceService
from docsearch_testkit.einvoice_gen import EInvoiceSet
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_index import Truth, index_dataset, load_truth

TOTAL_INVOICES: Final = 22
TOP_DETAILS_KEYS: Final = frozenset({"total_count", "page", "page_size", "invoices"})
ROW_DETAILS_KEYS: Final = frozenset(
    {
        "document_id",
        "file_name",
        "form",
        "serial",
        "number",
        "issue_date",
        "currency",
        "flags",
        "has_pdf",
    }
)
BAD_ARGUMENTS: Final[list[dict[str, object]]] = [
    {"period": "forever"},
    {"min_total": "ZZbad"},
    {"max_total": "1e9"},
    {"from": "2024-02-30"},
    {"to": "2024/12/31"},
    {"from": "2024-01-01", "period": "this-year"},
    {"from": "2024-12-31", "to": "2024-01-01"},
    {"min_total": "9000", "max_total": "1000"},
    {"limit": 51},
    {"limit": 0},
    {"page": 0},
    {"page": 10001},
    {"sort": "random"},
    {"flagged_only": "yes"},
    {"seller": 5},
    {"unknown": 1},
]


@pytest.fixture(scope="module")
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app data folder of this module, so the default index is not the user's."""
    data_dir = tmp_path_factory.mktemp("tool_invoices") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def truth(isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Truth, ...]:
    dataset: EInvoiceSet = index_dataset(
        tmp_path_factory.mktemp("tool_docs") / "docs", open_default_index
    )
    items = load_truth(dataset, open_default_index)
    assert len(items) == TOTAL_INVOICES
    return items


@pytest.fixture(scope="module")
def registry(truth: tuple[Truth, ...]) -> ToolRegistry:
    service = InvoiceService(open_default_index, today=date.today, index_exists=lambda: True)
    return ToolRegistry([InvoicesTool(service)])


def _call(
    registry: ToolRegistry, arguments: dict[str, object], access: AgentAccess = AgentAccess.TEXT
) -> ToolResult:
    return registry.call("get_invoices", arguments, access)


def _rows(result: ToolResult) -> list[dict[str, Any]]:
    return cast("list[dict[str, Any]]", result.data["invoices"])


def _ids(result: ToolResult) -> list[int]:
    return [int(row["document_id"]) for row in _rows(result)]


def _cli(*args: str) -> dict[str, Any]:
    """The JSON of ``docsearch invoices list``; exit 5 (no match) still prints the JSON.

    The tool lists XML invoices only until M15-T15, so the command is asked for that source alone.
    """
    result = CliRunner().invoke(app, ["--json", "invoices", "list", "--source", "xml", *args])
    return cast("dict[str, Any]", json.loads(result.stdout))


def _xml_totals(cli: dict[str, Any]) -> list[dict[str, Any]]:
    """The CLI totals without the two counts of PDF invoices, which must be 0 for XML ones."""
    lines = cast("list[dict[str, Any]]", cli["totals"])
    for line in lines:
        assert (line["to_check"], line["copies"]) == (0, 0)
    return [{k: v for k, v in line.items() if k not in ("to_check", "copies")} for line in lines]


def _cases(truth: tuple[Truth, ...]) -> dict[str, tuple[list[str], dict[str, object]]]:
    """Each parity case: the CLI arguments and the tool arguments that mean the same."""
    totals = sorted(item.invoice.total for item in truth)
    dates = sorted(item.invoice.issue_date for item in truth)
    seller = truth[0].invoice.seller.name
    code = next(item.invoice.seller.tax_code for item in truth if item.invoice.seller.tax_code)
    currency = truth[0].invoice.currency
    return {
        "all": (["--limit", "50"], {"limit": 50}),
        "seller": (["--seller", seller, "--limit", "50"], {"seller": seller, "limit": 50}),
        "buyer": (
            ["--buyer", truth[1].invoice.buyer.name, "--limit", "50"],
            {"buyer": truth[1].invoice.buyer.name, "limit": 50},
        ),
        "tax-code": (["--tax-code", code, "--limit", "50"], {"tax_code": code, "limit": 50}),
        "amounts": (
            ["--min", f"{totals[5]:f}", "--max", f"{totals[15]:f}", "--limit", "50"],
            {"min_total": f"{totals[5]:f}", "max_total": f"{totals[15]:f}", "limit": 50},
        ),
        "dates": (
            ["--from", dates[3].isoformat(), "--to", dates[15].isoformat(), "--limit", "50"],
            {"from": dates[3].isoformat(), "to": dates[15].isoformat(), "limit": 50},
        ),
        "flagged": (["--flagged", "--limit", "50"], {"flagged_only": True, "limit": 50}),
        "currency": (
            ["--currency", currency, "--limit", "50"],
            {"currency": currency, "limit": 50},
        ),
        "sort-total-desc": (
            ["--sort", "total-desc", "--limit", "50"],
            {"sort": "total-desc", "limit": 50},
        ),
        "sort-seller": (["--sort", "seller", "--limit", "50"], {"sort": "seller", "limit": 50}),
        "period": (
            ["--period", "this-year", "--limit", "50"],
            {"period": "this-year", "limit": 50},
        ),
        "second-page": (["--limit", "5", "--offset", "5"], {"limit": 5, "page": 2}),
        "combined": (
            ["--seller", seller, "--sort", "total-asc", "--limit", "50"],
            {"seller": seller, "sort": "total-asc", "limit": 50},
        ),
    }


CASE_NAMES: Final = (
    "all",
    "seller",
    "buyer",
    "tax-code",
    "amounts",
    "dates",
    "flagged",
    "currency",
    "sort-total-desc",
    "sort-seller",
    "period",
    "second-page",
    "combined",
)


@pytest.mark.parametrize("arguments", BAD_ARGUMENTS, ids=json.dumps)
def test_bad_arguments_are_refused_with_a_plain_message(
    registry: ToolRegistry, arguments: dict[str, object]
) -> None:
    result = _call(registry, arguments)
    assert result.is_error
    message = cast("str", result.data["error"])
    assert message
    assert "ZZbad" not in message and "1e9" not in message


def test_no_access_is_refused(registry: ToolRegistry) -> None:
    result = _call(registry, {}, AgentAccess.NONE)
    assert result.is_error


def test_details_rows_have_only_the_non_content_fields(
    registry: ToolRegistry, truth: tuple[Truth, ...]
) -> None:
    result = _call(registry, {"limit": 50}, AgentAccess.DETAILS)
    assert not result.is_error
    assert result.text_returned is False
    assert set(result.data) == TOP_DETAILS_KEYS
    assert result.data["total_count"] == TOTAL_INVOICES
    for row in _rows(result):
        assert set(row) == ROW_DETAILS_KEYS
        assert "content" not in row
        assert "\\" not in str(row["file_name"]) and "/" not in str(row["file_name"])
    text = json.dumps(result.data, ensure_ascii=False)
    for item in truth:
        for name in (item.invoice.seller.name, item.invoice.buyer.name):
            assert name not in text
        if item.invoice.seller.tax_code:
            assert item.invoice.seller.tax_code not in text
    assert set(_keys(result.data)) <= DETAIL_KEYS


def _keys(value: object) -> set[str]:
    """Every dict key inside ``value``, at any depth."""
    if isinstance(value, dict):
        found = set(cast("dict[str, object]", value))
        for item in cast("dict[str, object]", value).values():
            found |= _keys(item)
        return found
    if isinstance(value, list):
        return set().union(*(_keys(item) for item in cast("list[object]", value)))
    return set()


def test_text_rows_carry_the_document_content(
    registry: ToolRegistry, truth: tuple[Truth, ...]
) -> None:
    result = _call(registry, {"limit": 50})
    assert result.text_returned is True
    by_id = {item.invoice_id: item.invoice for item in truth}
    for row in _rows(result):
        invoice = by_id[int(row["document_id"])]
        content = cast("dict[str, Any]", row["content"])
        assert content["notice"] == DOCUMENT_CONTENT_NOTICE
        assert content["seller"] == invoice.seller.name
        assert content["buyer"] == invoice.buyer.name
        assert content["total"] == f"{invoice.total:f}"
    content = cast("dict[str, Any]", result.data["content"])
    assert content["notice"] == DOCUMENT_CONTENT_NOTICE


@pytest.mark.parametrize("name", [name for name in CASE_NAMES if name != "period"])
def test_the_parity_cases_really_find_invoices(
    registry: ToolRegistry, truth: tuple[Truth, ...], name: str
) -> None:
    """Without this, the parity check below could pass on two empty lists."""
    _, tool_args = _cases(truth)[name]
    assert _call(registry, tool_args).count > 0


@pytest.mark.parametrize("name", CASE_NAMES)
def test_text_result_equals_the_cli_json(
    registry: ToolRegistry, truth: tuple[Truth, ...], name: str
) -> None:
    cli_args, tool_args = _cases(truth)[name]
    cli = _cli(*cli_args)
    tool = _call(registry, tool_args)
    assert not tool.is_error
    assert [row["id"] for row in cli["invoices"]] == _ids(tool)
    assert cli["total"] == tool.data["total_count"]
    for cli_row, tool_row in zip(cli["invoices"], _rows(tool), strict=True):
        content = cast("dict[str, Any]", tool_row["content"])
        assert cli_row["flags"] == tool_row["flags"]
        assert cli_row["form"] == tool_row["form"]
        assert cli_row["serial"] == tool_row["serial"]
        assert cli_row["number"] == tool_row["number"]
        assert cli_row["issue_date"] == tool_row["issue_date"]
        assert cli_row["seller"] == content["seller"]
        assert cli_row["buyer"] == content["buyer"]
        assert cli_row["subtotal"] == content["subtotal"]
        assert cli_row["vat"] == content["vat"]
        assert cli_row["total"] == content["total"]
    assert _xml_totals(cli) == cast("dict[str, Any]", tool.data["content"])["totals"]


def test_details_and_text_list_the_same_invoices(registry: ToolRegistry) -> None:
    details = _call(registry, {"limit": 50}, AgentAccess.DETAILS)
    text = _call(registry, {"limit": 50}, AgentAccess.TEXT)
    assert _ids(details) == _ids(text)
    assert details.count == text.count == TOTAL_INVOICES


def test_pages_join_to_the_full_list(registry: ToolRegistry) -> None:
    full = _ids(_call(registry, {"limit": 50}, AgentAccess.DETAILS))
    joined: list[int] = []
    page = 1
    while True:
        result = _call(registry, {"limit": 3, "page": page}, AgentAccess.DETAILS)
        assert result.data["page"] == page
        ids = _ids(result)
        if not ids:
            break
        joined += ids
        page += 1
    assert joined == full
    assert len(full) == TOTAL_INVOICES


def test_a_page_past_the_end_is_empty_not_an_error(registry: ToolRegistry) -> None:
    result = _call(registry, {"limit": 50, "page": 9999})
    assert not result.is_error
    assert result.data["invoices"] == []
    assert result.data["total_count"] == TOTAL_INVOICES
    assert result.text_returned is False


def test_no_index_gives_an_empty_result() -> None:
    def never_connect() -> IndexConnection:
        raise AssertionError("no index file, so nothing may be opened")

    service = InvoiceService(never_connect, today=date.today, index_exists=lambda: False)
    result = ToolRegistry([InvoicesTool(service)]).call("get_invoices", {}, AgentAccess.TEXT)
    assert not result.is_error
    assert result.data["total_count"] == 0
    assert result.data["invoices"] == []
    assert cast("dict[str, Any]", result.data["content"])["totals"] == []
