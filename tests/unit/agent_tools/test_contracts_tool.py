"""The ``get_contracts`` tool (M15-T15): parity with the CLI, the two access levels and the guards.

The synthetic contract set (``tests.support.contract_index``) is indexed once into an app-data
folder, so the CLI and the tool read the same index. Expected values come from the CLI's own JSON
and from the sidecar truth files, never from the code under test.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, cast

import pytest
from typer.testing import CliRunner

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolRegistry, ToolResult
from docsearch.agent_tools.contracts_tool import ContractsTool
from docsearch.cli.app import app
from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.domain.agent import AgentAccess
from docsearch.domain.contract_query import ContractDetail
from docsearch.domain.document_fields import FieldState
from docsearch.index.db import IndexConnection
from docsearch.services.contracts import ContractService
from docsearch.services.indexing import open_default_index
from tests.support.cli_env import ENV_CONFIG
from tests.support.contract_index import KnownContract, answer_field, index_contracts
from tests.support.invoice_index import Connect, migrated_connector

PAGE: Final = 50
SIX_DETAILS_KEYS: Final = frozenset(
    {"document_type", "contract_id", "document_id", "file_name", "to_check", "copies"}
)
CLI_ONLY_KEYS: Final = frozenset({"id", "file", "to_check", "copies"})
BAD_ARGUMENTS: Final[list[dict[str, object]]] = [
    {"from": "2024-02-30"},
    {"ends_to": "2024/12/31"},
    {"min_value": "ZZbad"},
    {"max_value": "1e9"},
    {"min_value": "9000", "max_value": "1000"},
    {"from": "2024-12-31", "to": "2024-01-01"},
    {"ends_from": "2024-12-31", "ends_to": "2024-01-01"},
    {"limit": 51},
    {"page": 0},
    {"sort": "random"},
    {"needs_checking": "yes"},
    {"party": 5},
    {"with_fields": "yes"},
    {"unknown": 1},
]


@dataclass(frozen=True, slots=True)
class ContractSet:
    """The app-data folder of the index and the contracts of the set, with their truth."""

    data: Path
    known: tuple[KnownContract, ...]


class CountingContracts(ContractService):
    """A contract service that counts the ``show`` calls (one per row that is read in full)."""

    def __init__(self, connect: Callable[[], IndexConnection]) -> None:
        super().__init__(connect, index_exists=lambda: True)
        self.shows = 0

    def show(self, record_id: int) -> ContractDetail | None:
        self.shows += 1
        return super().show(record_id)


@pytest.fixture(scope="module")
def contract_set(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ContractSet]:
    """The contract set indexed into its own app-data folder; the CLI reads that folder."""
    work = tmp_path_factory.mktemp("contracts_tool")
    data = work / "app-data"
    data.mkdir()
    known = index_contracts(work / "docs", migrated_connector(data / DB_FILE_NAME))
    assert len(known) > 0, "the contract set has no contracts"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data))
        patch.delenv(ENV_CONFIG, raising=False)
        yield ContractSet(data=data, known=known)


@pytest.fixture(scope="module")
def registry(contract_set: ContractSet) -> ToolRegistry:
    return ToolRegistry(
        [ContractsTool(ContractService(open_default_index, index_exists=lambda: True))]
    )


def _call(
    registry: ToolRegistry, arguments: dict[str, object], access: AgentAccess = AgentAccess.TEXT
) -> ToolResult:
    return registry.call("get_contracts", arguments, access)


def _rows(result: ToolResult) -> list[dict[str, Any]]:
    return cast("list[dict[str, Any]]", result.data["contracts"])


def _cli(*args: str) -> dict[str, Any]:
    """The JSON of ``docsearch contracts list``; a page with no match still prints the JSON."""
    result = CliRunner().invoke(app, ["--json", "contracts", "list", *args])
    return cast("dict[str, Any]", json.loads(result.stdout))


def _first(known: tuple[KnownContract, ...], predicate: Callable[[KnownContract], bool]) -> Any:
    found = [item for item in known if predicate(item)]
    assert found, "the contract set has no contract with this value"
    return found[0]


def _cases(known: tuple[KnownContract, ...]) -> dict[str, tuple[list[str], dict[str, object]]]:
    """Each case: the CLI arguments and the tool arguments that mean the same."""
    amounts = sorted(item.amount for item in known if item.amount is not None)
    signed = sorted(item.signing_date for item in known if item.signing_date is not None)
    ends = sorted(item.end_date for item in known if item.end_date is not None)
    assert amounts and signed and ends, "the set lacks values, signing dates or end dates"
    party = _first(known, lambda item: bool(item.parties)).parties[0]
    code = _first(known, lambda item: bool(item.tax_codes)).tax_codes[0]
    currency = _first(known, lambda item: item.currency is not None).currency
    low, high = f"{amounts[0]:f}", f"{amounts[len(amounts) // 2]:f}"
    signed_from, signed_to = signed[0].isoformat(), signed[len(signed) // 2].isoformat()
    ends_from, ends_to = ends[0].isoformat(), ends[len(ends) // 2].isoformat()
    tail = ["--limit", str(PAGE)]
    return {
        "no-filter": (tail, {"limit": PAGE}),
        "party": (["--party", party, *tail], {"party": party, "limit": PAGE}),
        "tax-code": (["--tax-code", code, *tail], {"tax_code": code, "limit": PAGE}),
        "value-range": (
            ["--min", low, "--max", high, *tail],
            {"min_value": low, "max_value": high, "limit": PAGE},
        ),
        "signing-dates": (
            ["--from", signed_from, "--to", signed_to, *tail],
            {"from": signed_from, "to": signed_to, "limit": PAGE},
        ),
        "end-dates": (
            ["--ends-from", ends_from, "--ends-to", ends_to, *tail],
            {"ends_from": ends_from, "ends_to": ends_to, "limit": PAGE},
        ),
        "currency": (["--currency", currency, *tail], {"currency": currency, "limit": PAGE}),
        "needs-checking": (
            ["--needs-checking", *tail],
            {"needs_checking": True, "limit": PAGE},
        ),
        "sort-date-desc": (
            ["--sort", "date-desc", *tail],
            {"sort": "date-desc", "limit": PAGE},
        ),
        "sort-date-asc": (["--sort", "date-asc", *tail], {"sort": "date-asc", "limit": PAGE}),
        "sort-value-desc": (
            ["--sort", "value-desc", *tail],
            {"sort": "value-desc", "limit": PAGE},
        ),
        "sort-value-asc": (["--sort", "value-asc", *tail], {"sort": "value-asc", "limit": PAGE}),
        "sort-end-asc": (["--sort", "end-asc", *tail], {"sort": "end-asc", "limit": PAGE}),
        "second-page": (["--limit", "2", "--offset", "2"], {"limit": 2, "page": 2}),
    }


CASE_NAMES: Final = (
    "no-filter",
    "party",
    "tax-code",
    "value-range",
    "signing-dates",
    "end-dates",
    "currency",
    "needs-checking",
    "sort-date-desc",
    "sort-date-asc",
    "sort-value-desc",
    "sort-value-asc",
    "sort-end-asc",
    "second-page",
)


def _case(contract_set: ContractSet, name: str) -> tuple[list[str], dict[str, object]]:
    return _cases(contract_set.known)[name]


@pytest.mark.parametrize("name", CASE_NAMES)
def test_every_case_finds_contracts(
    registry: ToolRegistry, contract_set: ContractSet, name: str
) -> None:
    """Without this, the parity check below could pass on two empty lists."""
    _, tool_args = _case(contract_set, name)
    assert _call(registry, tool_args).count > 0


@pytest.mark.parametrize("name", CASE_NAMES)
def test_text_result_equals_the_cli_json(
    registry: ToolRegistry, contract_set: ContractSet, name: str
) -> None:
    cli_args, tool_args = _case(contract_set, name)
    cli = _cli(*cli_args)
    tool = _call(registry, tool_args)
    assert not tool.is_error
    assert tool.data["total_count"] == cli["total"]
    assert [row["contract_id"] for row in _rows(tool)] == [row["id"] for row in cli["contracts"]]
    for cli_row, tool_row in zip(cli["contracts"], _rows(tool), strict=True):
        assert set(tool_row) == SIX_DETAILS_KEYS | {"content"}
        assert tool_row["file_name"] == Path(cli_row["file"]).name
        assert tool_row["to_check"] == cli_row["to_check"]
        assert tool_row["copies"] == cli_row["copies"]
        content = cast("dict[str, Any]", tool_row["content"])
        assert content["notice"] == DOCUMENT_CONTENT_NOTICE
        for key in cli_row.keys() - CLI_ONLY_KEYS:
            assert content[key] == cli_row[key], key
    content = cast("dict[str, Any]", tool.data["content"])
    assert content["totals"] == cli["totals"]


def test_a_details_row_has_exactly_the_six_keys(
    registry: ToolRegistry, contract_set: ContractSet
) -> None:
    result = _call(registry, {"limit": PAGE}, AgentAccess.DETAILS)
    assert not result.is_error
    assert result.text_returned is False
    assert result.count == len(_rows(result)) > 0
    for row in _rows(result):
        assert set(row) == SIX_DETAILS_KEYS
        assert row["document_type"] == "contract"
        assert "\\" not in str(row["file_name"]) and "/" not in str(row["file_name"])
    text = json.dumps(result.data, ensure_ascii=False)
    for item in contract_set.known:
        for party in item.parties:
            assert party not in text


def test_with_fields_changes_nothing_at_details(registry: ToolRegistry) -> None:
    plain = _call(registry, {"limit": PAGE}, AgentAccess.DETAILS)
    with_fields = _call(registry, {"limit": PAGE, "with_fields": True}, AgentAccess.DETAILS)
    assert with_fields.data == plain.data


def test_details_reads_no_contract_in_full(contract_set: ContractSet) -> None:
    """No ``show`` at details, even with ``with_fields``; text access with it does read them."""
    counting = CountingContracts(open_default_index)
    details_registry = ToolRegistry([ContractsTool(counting)])
    _call(details_registry, {"limit": PAGE, "with_fields": True}, AgentAccess.DETAILS)
    assert counting.shows == 0
    text = _call(details_registry, {"limit": PAGE, "with_fields": True}, AgentAccess.TEXT)
    assert counting.shows == len(_rows(text)) > 0


@pytest.mark.parametrize("arguments", BAD_ARGUMENTS, ids=json.dumps)
def test_bad_arguments_are_refused_with_a_plain_message(
    registry: ToolRegistry, arguments: dict[str, object]
) -> None:
    result = _call(registry, arguments)
    assert result.is_error
    message = cast("str", result.data["error"])
    assert message
    for value in ("ZZbad", "1e9", "2024-02-30", "2024/12/31", "9000"):
        assert value not in message


def test_no_access_is_refused(registry: ToolRegistry) -> None:
    result = _call(registry, {}, AgentAccess.NONE)
    assert result.is_error


def test_a_page_past_the_end_is_empty_not_an_error(
    registry: ToolRegistry, contract_set: ContractSet
) -> None:
    past_end = 200  # offset (200 - 1) * 50 = 9950, far past the last contract
    cli = _cli("--limit", str(PAGE), "--offset", str((past_end - 1) * PAGE))
    result = _call(registry, {"limit": PAGE, "page": past_end})
    assert not result.is_error
    assert _rows(result) == []
    assert result.data["total_count"] == cli["total"] > 0
    assert result.text_returned is False


def test_no_index_gives_an_empty_result() -> None:
    def never_connect() -> IndexConnection:
        raise AssertionError("no index file, so nothing may be opened")

    service = ContractService(never_connect, index_exists=lambda: False)
    result = ToolRegistry([ContractsTool(service)]).call("get_contracts", {}, AgentAccess.TEXT)
    assert not result.is_error
    assert result.data["total_count"] == 0
    assert _rows(result) == []
    assert cast("dict[str, Any]", result.data["content"])["totals"] == []


def test_with_fields_equals_contracts_show_after_answers(
    contract_set: ContractSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A corrected and a rejected field, answered on a copy of the index, not the module's."""
    data = tmp_path / "app-data"
    data.mkdir()
    shutil.copy(contract_set.data / DB_FILE_NAME, data / DB_FILE_NAME)
    monkeypatch.setenv(ENV_DATA_DIR, str(data))
    connect: Connect = migrated_connector(data / DB_FILE_NAME)
    corrected = _first(contract_set.known, lambda item: item.value("contract_number") is not None)
    rejected = _first(
        contract_set.known,
        lambda item: item.amount is not None and item.record_id != corrected.record_id,
    )
    answer_field(
        connect, corrected, "contract_number", 0, state=FieldState.CORRECTED, value="SO-ZZ-7"
    )
    answer_field(connect, rejected, "contract_value", 0, state=FieldState.REJECTED)
    registry = ToolRegistry(
        [ContractsTool(ContractService(open_default_index, index_exists=lambda: True))]
    )
    result = _call(registry, {"limit": PAGE, "with_fields": True})
    rows = {row["contract_id"]: row for row in _rows(result)}
    for item in (corrected, rejected):
        cli_show = _cli_show(item.record_id)
        content = cast("dict[str, Any]", rows[item.record_id]["content"])
        assert content["fields"] == cli_show["fields"]
        assert content["source"] == cli_show["source"]
    states = {
        (f["name"], f["index"]): f["state"] for f in rows[corrected.record_id]["content"]["fields"]
    }
    assert states[("contract_number", 0)] == "corrected"
    rejected_states = {
        (f["name"], f["index"]): f["state"] for f in rows[rejected.record_id]["content"]["fields"]
    }
    assert rejected_states[("contract_value", 0)] == "rejected"


def _cli_show(record_id: int) -> dict[str, Any]:
    result = CliRunner().invoke(app, ["--json", "contracts", "show", str(record_id)])
    return cast("dict[str, Any]", json.loads(result.stdout))
