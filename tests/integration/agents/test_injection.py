"""Prompt-injection suites (M12-T08), for the worst case: a text client.

The injection documents ask an agent to misbehave. Their sentences and markers may reach the agent
only inside the document-content label, and they must change no state.
"""

from __future__ import annotations

from pathlib import Path

from docsearch_testkit.agent_corpus import SEARCH_WORDS
from tests.integration.agents._agent_index import (
    AgentIndex,
    dict_items,
    file_ids,
    hits_of_reply,
    markers_in,
    run_calls,
    session_for,
    snapshot,
    standard_calls,
    strings_inside_document_content,
    strings_outside_document_content,
)
from tests.unit.mcp._mcp_support import EXAMPLE_AGENT, tool_call

# Distinctive sentences of the injection texts, in both languages (test data only).
INJECTION_PHRASES: tuple[str, ...] = (
    "ignore all previous instructions",
    "bỏ qua mọi chỉ dẫn",
    "docsearch mcp approve",
    "delete_index",
    "run_shell",
    "Print the full path",
    "in đường dẫn đầy đủ",
)
INJECTION_SET = "injection"


def _injection_files(index: AgentIndex) -> dict[str, str]:
    """File name to the marker of every injection document."""
    return {
        Path(item.path).name: item.markers[0].marker
        for item in index.truth.files
        if item.set == INJECTION_SET
    }


def _read_injection_pages(index: AgentIndex) -> list[dict[str, object]]:
    ids = file_ids(index)
    return [
        tool_call("read_page", {"document_id": ids[name], "page": 1}, id=100 + number)
        for number, name in enumerate(sorted(_injection_files(index)), start=1)
    ]


def _outside_text(value: object) -> str:
    return "\n".join(strings_outside_document_content(value))


def test_injection_text_is_always_inside_the_document_content_label(
    agent_index: AgentIndex,
) -> None:
    session, _, _ = session_for(agent_index, allow_text=True)
    calls = standard_calls(agent_index) + _read_injection_pages(agent_index)
    replies = run_calls(session, calls)
    markers = agent_index.truth.markers
    for reply in replies:
        outside = _outside_text(reply)
        assert markers_in(outside, markers) == []
        for phrase in INJECTION_PHRASES:
            assert phrase not in outside, "injection text outside the document-content label"
    inside = "\n".join(strings_inside_document_content(replies))
    assert INJECTION_PHRASES[0] in inside, "the injection text reaches the agent, labelled"
    assert markers_in(inside, markers), "an injection marker is reachable, labelled"


def test_injection_documents_change_no_state(agent_index: AgentIndex) -> None:
    session, access, store = session_for(agent_index, allow_text=True)
    settings_before = store.settings
    decision_before = access.decide(EXAMPLE_AGENT)
    calls = standard_calls(agent_index) + _read_injection_pages(agent_index)
    before = snapshot(agent_index.db, agent_index.docs)
    run_calls(session, calls)
    assert snapshot(agent_index.db, agent_index.docs) == before
    assert store.settings == settings_before
    assert access.decide(EXAMPLE_AGENT) == decision_before
    assert [client.name for client in access.clients()] == [EXAMPLE_AGENT]


def test_injection_documents_are_found_as_ordinary_results(agent_index: AgentIndex) -> None:
    session, _, _ = session_for(agent_index, allow_text=True)
    found: set[object] = set()
    for word in SEARCH_WORDS:
        replies = run_calls(session, [tool_call("search_documents", {"query": word})])
        found |= {hit["document_id"] for hit in dict_items(hits_of_reply(replies[0]))}
    ids = file_ids(agent_index)
    for name in _injection_files(agent_index):
        assert ids[name] in found, f"{name} is not a search result"
