"""``search_documents`` returns the explanation, and the kinds for clients with text (M14-T07)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from docsearch.agent_tools.base import ToolRegistry, ToolResult
from docsearch.agent_tools.search_tool import SearchDocumentsTool
from docsearch.config.settings import Settings
from docsearch.domain.agent import AgentAccess
from docsearch.domain.search_explain import explanation_to_dict
from docsearch.services.search import SearchService
from tests.unit.agent_tools._agent_seed import PACKS, ROOTS, connect_to, seed_index


@pytest.fixture
def db(tmp_path: Path) -> Path:
    seed_index(tmp_path)
    return tmp_path / "index.db"


def _service(db: Path) -> SearchService:
    return SearchService(Settings(), connect=connect_to(db), packs=PACKS)


def _call(db: Path, access: AgentAccess, query: str = "hop dong") -> ToolResult:
    tool = SearchDocumentsTool(_service(db), ROOTS)
    return ToolRegistry([tool]).call("search_documents", {"query": query}, access)


def _hits(result: ToolResult) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", result.data["hits"])


def test_text_access_gets_the_explanation_and_the_snippet_kinds(db: Path) -> None:
    result = _call(db, AgentAccess.TEXT)

    assert result.data["explanation"] == explanation_to_dict(_service(db).explain("hop dong"))
    assert _hits(result)
    for hit in _hits(result):
        snippet = cast("dict[str, object]", hit["snippet"])
        kinds = cast("list[str]", snippet["kinds"])
        highlights = cast("list[list[int]]", snippet["highlights"])
        assert len(kinds) == len(highlights)
        assert set(kinds) <= {"exact", "normalized"}


def test_details_access_gets_no_explanation_no_text_and_no_kinds(db: Path) -> None:
    result = _call(db, AgentAccess.DETAILS)

    assert "explanation" not in result.data  # the query words are the user's; text clients only
    assert _hits(result)
    assert all("snippet" not in hit for hit in _hits(result))
    assert "kinds" not in json.dumps(result.data)


def test_browse_has_no_explanation(db: Path) -> None:
    tool = SearchDocumentsTool(_service(db), ROOTS)
    browse = ToolRegistry([tool]).call("search_documents", {"type": "pdf"}, AgentAccess.DETAILS)

    assert browse.data["browse"] is True
    assert "explanation" not in browse.data


def test_input_schema_has_no_explanation_or_kinds(db: Path) -> None:
    schema = json.dumps(SearchDocumentsTool(_service(db), ROOTS).input_schema())

    assert "explanation" not in schema
    assert "kinds" not in schema
