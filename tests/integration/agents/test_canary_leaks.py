"""Canary leaks (M12-T08, M13-T16).

No marker reaches a details client, and text reaches text clients only inside the document-content
label. The corpus is really indexed (see ``conftest.py``). The canary set holds the corpus markers
and the invoice canary, which sits in an invoice seller name and a line description and is reached
through ``get_invoices``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from docsearch.mcp.session import McpSession
from tests.integration.agents._agent_index import (
    INVOICE_CANARY,
    AgentIndex,
    Reply,
    all_markers,
    audit_messages,
    canary_markers,
    file_log_lines,
    hits_of_reply,
    is_error_reply,
    log_text,
    markers_in,
    run_calls,
    session_for,
    standard_calls,
    strings_inside_document_content,
    strings_outside_document_content,
    tool_call_count,
)
from tests.unit.mcp._mcp_support import tool_call

# The marker kinds of the truth file (``CorpusMarker.where``) that a text client can reach.
NEAR_KIND = "near"
OCR_KIND = "ocr"


def _details_run(index: AgentIndex) -> tuple[McpSession, list[dict[str, object]]]:
    session, _, _ = session_for(index, allow_text=False)
    return session, standard_calls(index)


def _text_run(index: AgentIndex) -> tuple[McpSession, list[dict[str, object]]]:
    session, _, _ = session_for(index, allow_text=True)
    return session, standard_calls(index)


def _markers_of_kind(index: AgentIndex, kind: str) -> set[str]:
    return {
        marker.marker
        for item in index.truth.files
        for marker in item.markers
        if marker.where == kind
    }


def _invoice_list(session: McpSession, arguments: dict[str, object]) -> dict[str, object]:
    """The structured data of one ``get_invoices`` call, with its id as the request id."""
    reply = session.handle(tool_call("get_invoices", arguments, id=900))
    assert reply is not None
    result = cast("dict[str, object]", reply["result"])
    return cast("dict[str, object]", result["structuredContent"])


def test_no_marker_in_any_details_reply(agent_index: AgentIndex) -> None:
    session, calls = _details_run(agent_index)
    replies = run_calls(session, calls)
    found_hits = [hit for reply in replies for hit in hits_of_reply(reply)]
    assert found_hits, "the call set must find documents, or the leak check proves nothing"
    text = json.dumps(replies, ensure_ascii=False)
    assert markers_in(text, all_markers(agent_index)) == []


def test_details_list_finds_the_invoice_without_its_text(agent_index: AgentIndex) -> None:
    session, _, _ = session_for(agent_index, allow_text=False)
    listed = _invoice_list(session, {"limit": 50})
    invoices = cast("list[dict[str, object]]", listed["invoices"])
    assert invoices, "the invoice canary must be indexed, or the leak check proves nothing"
    assert INVOICE_CANARY not in json.dumps(listed, ensure_ascii=False)
    assert "content" not in json.dumps(invoices, ensure_ascii=False)


def test_both_canary_records_are_listed_at_details(agent_index: AgentIndex) -> None:
    """The guard of the record leaks: both canary records are listed at details."""
    session, _, _ = session_for(agent_index, allow_text=False)
    contracts = _structured(session, "get_contracts", {"limit": 50})
    listed_contracts = {row["contract_id"] for row in cast("list[object]", contracts["contracts"])}
    assert agent_index.canaries.contract_id in listed_contracts
    invoices = _structured(session, "get_invoices", {"limit": 50, "source": "pdf"})
    refs = {row["ref"] for row in cast("list[object]", invoices["invoices"])}
    assert f"r{agent_index.canaries.record_id}" in refs


def test_text_client_with_fields_gets_every_canary_marker_inside_content(
    agent_index: AgentIndex,
) -> None:
    """Every field of both canary records reaches a text client, only inside content."""
    session, _, _ = session_for(agent_index, allow_text=True)
    replies = run_calls(session, standard_calls(agent_index))
    markers = canary_markers()
    inside = markers_in("\n".join(strings_inside_document_content(replies)), markers)
    assert set(inside) == set(markers)
    for reply in replies:
        outside = "\n".join(strings_outside_document_content(reply))
        assert markers_in(outside, markers) == []


def _structured(session: McpSession, name: str, arguments: dict[str, object]) -> dict[str, object]:
    """The structured data of one tool call, with its id as the request id."""
    reply = session.handle(tool_call(name, arguments, id=901))
    assert reply is not None
    result = cast("dict[str, object]", reply["result"])
    return cast("dict[str, object]", result["structuredContent"])


def test_no_marker_in_errors(agent_index: AgentIndex) -> None:
    session, calls = _details_run(agent_index)
    replies = run_calls(session, calls)
    errors: list[Reply] = [reply for reply in replies if is_error_reply(reply)]
    assert len(errors) >= 3, "bad arguments, unknown tool and an invalid page must be errors"
    text = json.dumps(errors, ensure_ascii=False)
    assert markers_in(text, all_markers(agent_index)) == []


def test_no_marker_in_logs_or_audit(
    agent_index: AgentIndex, log_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, calls = _details_run(agent_index)
    run_calls(session, calls)
    assert markers_in(log_text(caplog, log_dir), all_markers(agent_index)) == []
    expected = tool_call_count(calls)
    assert len(audit_messages(caplog)) == expected
    file_audit = [line for line in file_log_lines(log_dir) if "agent call" in line]
    assert len(file_audit) == expected


def test_text_client_gets_markers_only_inside_document_content(
    agent_index: AgentIndex, log_dir: Path
) -> None:
    session, calls = _text_run(agent_index)
    replies = run_calls(session, calls)
    markers = all_markers(agent_index)
    inside = set(markers_in("\n".join(strings_inside_document_content(replies)), markers))
    assert inside & _markers_of_kind(agent_index, NEAR_KIND), "a NEAR marker must be reachable"
    assert inside & _markers_of_kind(agent_index, OCR_KIND), "the OCR marker must be reachable"
    assert INVOICE_CANARY in inside, "the invoice canary must be reachable for a text client"
    for reply in replies:
        outside = "\n".join(strings_outside_document_content(reply))
        assert markers_in(outside, markers) == []


def test_text_client_logs_hold_no_marker_either(
    agent_index: AgentIndex, log_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, calls = _text_run(agent_index)
    run_calls(session, calls)
    assert markers_in(log_text(caplog, log_dir), all_markers(agent_index)) == []
