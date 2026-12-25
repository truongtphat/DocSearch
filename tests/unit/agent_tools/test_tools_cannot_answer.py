"""The list tools cannot confirm or correct a field (M15-T15).

No module of the agent tools or of the MCP server imports the answer service, and no call with text
access changes the stored records or the answers. The index is the contract set (its answers are
made here, on the test's own folder), and the snapshot is the one of the read-only suite.
"""

from __future__ import annotations

import ast
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

import pytest

from docsearch.agent_tools.base import ToolRegistry
from docsearch.agent_tools.contracts_tool import ContractsTool
from docsearch.agent_tools.invoices_tool import InvoicesTool
from docsearch.domain.agent import AgentAccess
from docsearch.domain.document_fields import FieldState
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from tests.integration.agents._agent_index import snapshot
from tests.support.contract_index import KnownContract, answer_field, index_contracts
from tests.support.invoice_index import Connect, migrated_connector

SRC: Final = Path(__file__).resolve().parents[3] / "src" / "docsearch"
GUARDED_PACKAGES: Final = (SRC / "agent_tools", SRC / "mcp")
FORBIDDEN_IMPORT: Final = "docsearch.services.field_answers"
ANSWER_TOOL_NAMES: Final = ("confirm_field", "correct_field", "answer_field", "reject_field")


def _imports_of(path: Path) -> set[str]:
    """Every dotted name a file imports, from its syntax tree: ``import a.b`` gives ``a.b``, and
    ``from a import b`` gives ``a`` and ``a.b``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _modules_of(folder: Path) -> list[Path]:
    return sorted(folder.rglob("*.py"))


@pytest.fixture(scope="module")
def answered(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, KnownContract]:
    """The contract set with one answer already stored: its folder, its index and the contract."""
    work = tmp_path_factory.mktemp("tools_cannot_answer")
    db = work / "index.db"
    docs = work / "docs"
    connect: Connect = migrated_connector(db)
    known = index_contracts(docs, connect)
    target = next(item for item in known if item.value("contract_number") is not None)
    answer_field(connect, target, "contract_number", 0, state=FieldState.CORRECTED, value="SO-Q-1")
    return db, docs, target


def _registry(db: Path) -> ToolRegistry:
    connect: Connect = migrated_connector(db)
    return ToolRegistry(
        [
            ContractsTool(ContractService(connect, index_exists=lambda: True)),
            InvoicesTool(InvoiceListService(connect, today=date.today, index_exists=lambda: True)),
        ]
    )


TEXT_CALLS: Final[list[tuple[str, dict[str, object]]]] = [
    ("get_contracts", {"limit": 50}),
    ("get_contracts", {"limit": 50, "with_fields": True}),
    ("get_contracts", {"needs_checking": True, "with_fields": True, "sort": "value-asc"}),
    ("get_contracts", {"party": "zz", "with_fields": True}),
    ("get_contracts", {"min_value": "many", "with_fields": True}),
    ("get_invoices", {"limit": 50, "with_fields": True}),
    ("get_invoices", {"source": "pdf", "needs_checking": True, "with_fields": True}),
    ("get_invoices", {"source": "csv", "with_fields": True}),
]


def test_no_agent_tool_or_mcp_module_imports_the_answer_service() -> None:
    checked = [path for folder in GUARDED_PACKAGES for path in _modules_of(folder)]
    assert checked, "the agent tools and the MCP server have modules"
    for path in checked:
        assert FORBIDDEN_IMPORT not in _imports_of(path), path.name


def test_no_tool_is_named_for_an_answer(answered: tuple[Path, Path, KnownContract]) -> None:
    db, _docs, _target = answered
    registry = _registry(db)
    listed = {tool.name for tool in registry.listed(AgentAccess.TEXT)}
    assert listed == {"get_contracts", "get_invoices"}
    for name in ANSWER_TOOL_NAMES:
        result = registry.call(name, {}, AgentAccess.TEXT)
        assert result.is_error, name


def test_text_calls_change_no_record_and_no_answer(
    answered: tuple[Path, Path, KnownContract],
) -> None:
    db, docs, target = answered
    before = snapshot(db, docs)
    registry = _registry(db)
    results = [registry.call(name, args, AgentAccess.TEXT) for name, args in TEXT_CALLS]
    assert snapshot(db, docs) == before
    shown = _corrected_states(registry, target)
    assert shown[("contract_number", 0)] == "corrected", "the answer must be in effect"
    assert results[0].text_returned is True


def _corrected_states(registry: ToolRegistry, target: KnownContract) -> dict[tuple[str, int], str]:
    result = registry.call("get_contracts", {"limit": 50, "with_fields": True}, AgentAccess.TEXT)
    rows = cast("list[dict[str, Any]]", result.data["contracts"])
    row = next(item for item in rows if item["contract_id"] == target.record_id)
    fields = cast("list[dict[str, Any]]", row["content"]["fields"])
    return {(str(item["name"]), int(item["index"])): str(item["state"]) for item in fields}
