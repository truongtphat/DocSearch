"""The proof of M12-T02: a details client never gets document text (plan, D-086).

The index holds a canary marker in one page. Every tool is called with file-details access
through the registry, with many argument sets. No result may hold the marker, no text field and
no key outside ``shaping.DETAIL_KEYS``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Final, cast

import pytest

from docsearch.agent_tools import DETAIL_KEYS, ToolRegistry, build_registry
from docsearch.agent_tools.base import ToolResult
from docsearch.config.settings import Settings
from docsearch.domain.agent import AgentAccess
from docsearch.domain.search_spec import MatchType
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService
from tests.unit.agent_tools._agent_seed import PACKS, ROOTS, connect_to, seed_index

MARKER: Final = "zqcanarytext"
INVOICE_ARGUMENTS: Final[list[dict[str, object]]] = [
    {},
    {"seller": MARKER},
    {"min_total": "1000", "max_total": "5000000.50"},
    {"period": "this-year", "sort": "total-desc", "flagged_only": True},
    {"from": "2024-01-01", "to": "2024-12-31", "currency": "VND", "limit": 50, "page": 2},
    {"tax_code": "0100000000", "sort": "seller"},
]
SEARCH_ARGUMENTS: Final[list[dict[str, object]]] = [
    {"query": "thue"},
    {"query": MARKER},
    {"query": MARKER, "match": "phrase"},
    *[{"query": "hop dong", "match": match.value} for match in MatchType],
    {"query": "thue", "sort": "newest"},
    {"query": "thue", "sort": "oldest", "limit": 50, "page": 1},
    {"query": "thue", "period": "this-year"},
    {"query": "thue", "from": "2000-01-01", "to": "2100-12-31"},
    {"query": "scan", "type": "pdf"},
    {"type": "pdf"},
    {"type": "docx", "sort": "newest"},
    {"folder": "2024"},
    {"query": "", "indexed_folder": 2},
]


def _registry(db: Path) -> ToolRegistry:
    return build_registry(
        search=SearchService(Settings(), connect=connect_to(db), packs=PACKS),
        pages=PageTextService(connect=connect_to(db)),
        status=StatusService(connect=connect_to(db), exists=lambda: True),
        roots=ROOTS,
        invoices=InvoiceListService(connect_to(db), today=date.today, index_exists=lambda: True),
        contracts=ContractService(connect_to(db), index_exists=lambda: True),
    )


def _keys(value: object) -> set[str]:
    """Every dict key anywhere inside ``value``."""
    if isinstance(value, Mapping):
        found: set[str] = set()
        for key, item in cast("Mapping[str, object]", value).items():
            found.add(key)
            found |= _keys(item)
        return found
    if isinstance(value, list):
        found_in_list: set[str] = set()
        for item in cast("list[object]", value):
            found_in_list |= _keys(item)
        return found_in_list
    return set()


def _assert_no_text(result: ToolResult) -> None:
    assert MARKER not in json.dumps(result.data)
    assert result.text_returned is False
    assert _keys(result.data) <= DETAIL_KEYS
    assert "snippet" not in _keys(result.data)
    assert "content" not in _keys(result.data)


@pytest.fixture
def db(tmp_path: Path) -> Path:
    """The synthetic index with the marker in one page."""
    seed_index(tmp_path, marker=MARKER)
    return tmp_path / "index.db"


@pytest.mark.parametrize("arguments", SEARCH_ARGUMENTS, ids=json.dumps)
def test_search_for_details_holds_no_text(db: Path, arguments: dict[str, object]) -> None:
    result = _registry(db).call("search_documents", arguments, AgentAccess.DETAILS)
    assert not result.is_error
    _assert_no_text(result)


@pytest.mark.parametrize("arguments", INVOICE_ARGUMENTS, ids=json.dumps)
def test_invoices_for_details_holds_no_text(db: Path, arguments: dict[str, object]) -> None:
    result = _registry(db).call("get_invoices", arguments, AgentAccess.DETAILS)
    assert not result.is_error
    _assert_no_text(result)


def test_index_status_for_details_holds_no_text(db: Path) -> None:
    result = _registry(db).call("index_status", None, AgentAccess.DETAILS)
    assert not result.is_error
    _assert_no_text(result)


def test_read_page_is_not_callable_for_details(db: Path) -> None:
    result = _registry(db).call("read_page", {"document_id": 1, "page": 2}, AgentAccess.DETAILS)
    assert result.is_error
    _assert_no_text(result)


def test_the_marker_is_really_in_the_index(db: Path) -> None:
    """Without this the proof above could pass on an empty index."""
    result = _registry(db).call("search_documents", {"query": MARKER}, AgentAccess.TEXT)
    assert result.text_returned is True
    assert MARKER in json.dumps(result.data)
