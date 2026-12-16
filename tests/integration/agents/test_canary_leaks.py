"""Canary leaks (M12-T08): no marker reaches a details client, and text reaches text clients only
inside the document-content label. The corpus is really indexed (see ``conftest.py``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsearch.mcp.session import McpSession
from tests.integration.agents._agent_index import (
    AgentIndex,
    Reply,
    audit_messages,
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


def test_no_marker_in_any_details_reply(agent_index: AgentIndex) -> None:
    session, calls = _details_run(agent_index)
    replies = run_calls(session, calls)
    found_hits = [hit for reply in replies for hit in hits_of_reply(reply)]
    assert found_hits, "the call set must find documents, or the leak check proves nothing"
    text = json.dumps(replies, ensure_ascii=False)
    assert markers_in(text, agent_index.truth.markers) == []


def test_no_marker_in_errors(agent_index: AgentIndex) -> None:
    session, calls = _details_run(agent_index)
    replies = run_calls(session, calls)
    errors: list[Reply] = [reply for reply in replies if is_error_reply(reply)]
    assert len(errors) >= 3, "bad arguments, unknown tool and an invalid page must be errors"
    text = json.dumps(errors, ensure_ascii=False)
    assert markers_in(text, agent_index.truth.markers) == []


def test_no_marker_in_logs_or_audit(
    agent_index: AgentIndex, log_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, calls = _details_run(agent_index)
    run_calls(session, calls)
    assert markers_in(log_text(caplog, log_dir), agent_index.truth.markers) == []
    expected = tool_call_count(calls)
    assert len(audit_messages(caplog)) == expected
    file_audit = [line for line in file_log_lines(log_dir) if "agent call" in line]
    assert len(file_audit) == expected


def test_text_client_gets_markers_only_inside_document_content(
    agent_index: AgentIndex, log_dir: Path
) -> None:
    session, calls = _text_run(agent_index)
    replies = run_calls(session, calls)
    markers = agent_index.truth.markers
    inside = set(markers_in("\n".join(strings_inside_document_content(replies)), markers))
    assert inside & _markers_of_kind(agent_index, NEAR_KIND), "a NEAR marker must be reachable"
    assert inside & _markers_of_kind(agent_index, OCR_KIND), "the OCR marker must be reachable"
    for reply in replies:
        outside = "\n".join(strings_outside_document_content(reply))
        assert markers_in(outside, markers) == []


def test_text_client_logs_hold_no_marker_either(
    agent_index: AgentIndex, log_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, calls = _text_run(agent_index)
    run_calls(session, calls)
    assert markers_in(log_text(caplog, log_dir), agent_index.truth.markers) == []
