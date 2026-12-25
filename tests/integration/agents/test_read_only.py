"""Read-only suites (M12-T08): read_page is hidden and refused for details clients, every tool is
annotated read-only, and no call writes the index or the documents."""

from __future__ import annotations

from docsearch.agent_tools import DOCUMENT_CONTENT_NOTICE
from tests.integration.agents._agent_index import (
    AgentIndex,
    activity_rows,
    dict_items,
    file_ids,
    labelled_strings,
    markers_in,
    run_calls,
    session_for,
    snapshot,
    standard_calls,
)
from tests.unit.mcp._mcp_support import EXAMPLE_AGENT, modern, result_of, tool_call

DETAILS_TOOLS = ["search_documents", "index_status", "get_invoices", "get_contracts"]
TEXT_TOOLS = ["search_documents", "read_page", "index_status", "get_invoices", "get_contracts"]
FIRST_TEXT_FILE = "canary_text_01.pdf"


def _listed(index: AgentIndex, *, allow_text: bool) -> list[dict[str, object]]:
    session, _, _ = session_for(index, allow_text=allow_text)
    return dict_items(result_of(session.handle(modern("tools/list")))["tools"])


def _listed_names(index: AgentIndex, *, allow_text: bool) -> list[object]:
    return [tool["name"] for tool in _listed(index, allow_text=allow_text)]


def test_details_client_does_not_see_read_page(agent_index: AgentIndex) -> None:
    assert _listed_names(agent_index, allow_text=False) == DETAILS_TOOLS


def test_text_client_lists_read_page(agent_index: AgentIndex) -> None:
    assert _listed_names(agent_index, allow_text=True) == TEXT_TOOLS


def test_details_client_read_page_call_is_refused(agent_index: AgentIndex) -> None:
    session, _, _ = session_for(agent_index, allow_text=False)
    document_id = file_ids(agent_index)[FIRST_TEXT_FILE]
    reply = session.handle(tool_call("read_page", {"document_id": document_id, "page": 1}))
    result = result_of(reply)
    assert result["isError"] is True
    assert result["structuredContent"] == {"error": "unknown tool: read_page"}
    assert markers_in(str(reply), agent_index.truth.markers) == []


def test_text_client_sees_and_can_call_read_page(agent_index: AgentIndex) -> None:
    session, _, _ = session_for(agent_index, allow_text=True)
    document_id = file_ids(agent_index)[FIRST_TEXT_FILE]
    reply = session.handle(tool_call("read_page", {"document_id": document_id, "page": 1}))
    result = result_of(reply)
    assert result["isError"] is False
    data = result["structuredContent"]
    assert isinstance(data, dict)
    content = data["content"]
    assert isinstance(content, dict)
    assert content["notice"] == DOCUMENT_CONTENT_NOTICE
    assert isinstance(content["text"], str)
    first = [item for item in agent_index.truth.files if item.path.endswith(FIRST_TEXT_FILE)]
    near = [m.marker for item in first for m in item.markers if m.where == "near"]
    assert near and near[0] in content["text"], "page 1 of the first text file holds its marker"


def test_every_tool_is_annotated_read_only(agent_index: AgentIndex) -> None:
    tools = _listed(agent_index, allow_text=True)
    assert tools
    for tool in tools:
        annotations = tool["annotations"]
        assert isinstance(annotations, dict)
        assert annotations["readOnlyHint"] is True, tool["name"]
        assert annotations["destructiveHint"] is False, tool["name"]


def test_no_tool_writes_the_index_or_the_documents(agent_index: AgentIndex) -> None:
    for allow_text in (True, False):
        session, _, _ = session_for(agent_index, allow_text=allow_text)
        calls = standard_calls(agent_index)
        before = snapshot(agent_index.db, agent_index.docs)
        run_calls(session, calls)
        assert snapshot(agent_index.db, agent_index.docs) == before, f"allow_text={allow_text}"


def test_calls_add_only_activity_rows_without_any_content(agent_index: AgentIndex) -> None:
    for allow_text in (True, False):
        session, _, _ = session_for(agent_index, allow_text=allow_text)
        calls = standard_calls(agent_index)
        known = {row["id"] for row in activity_rows(agent_index.db)}
        run_calls(session, calls)
        added = [row for row in activity_rows(agent_index.db) if row["id"] not in known]

        assert added
        assert len(added) <= len(calls)
        for row in added:
            assert set(row) == {"id", "at", "client", "tool", "allowed"}
            assert row["client"] == EXAMPLE_AGENT
            assert row["tool"] in {*TEXT_TOOLS, "unknown"}
            assert row["allowed"] in (0, 1)
        assert markers_in(str(added), agent_index.truth.markers) == []


def test_labelled_strings_marks_only_content_text() -> None:
    value: dict[str, object] = {
        "content": {"notice": DOCUMENT_CONTENT_NOTICE, "text": "inside"},
        "other": "outside",
    }
    assert list(labelled_strings(value)) == [
        (DOCUMENT_CONTENT_NOTICE, False),
        ("inside", True),
        ("outside", False),
    ]
