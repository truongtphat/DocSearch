"""The audit line: one per tools/call, exact format, and no argument or document text (M12-T03)."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from docsearch.agent_tools.base import ToolRegistry, ToolResult
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION, AgentAccess
from docsearch.mcp.audit import AUDIT_LOGGER, audit_call
from docsearch.mcp.session import McpSession
from docsearch.services.agent_access import AgentAccessService
from tests.unit.agent_tools._agent_seed import seed_index
from tests.unit.mcp._mcp_support import (
    EXAMPLE_AGENT,
    SettingsStore,
    build_access,
    build_session,
    enabled_settings,
    tool_call,
)


def _audit_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == AUDIT_LOGGER]


def test_audit_line_has_the_exact_format(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="docsearch"):
        audit_call("Example Agent", "search_documents", "ok", 3, 12, text=False)
        audit_call(None, "unknown", "refused:no_name", 0, 0, text=False)
        audit_call("local-helper", "read_page", "ok", 1, 7, text=True)
    assert _audit_lines(caplog) == [
        "agent call client=Example Agent tool=search_documents outcome=ok count=3 ms=12 text=no",
        "agent call client=- tool=unknown outcome=refused:no_name count=0 ms=0 text=no",
        "agent call client=local-helper tool=read_page outcome=ok count=1 ms=7 text=yes",
    ]


@pytest.fixture
def session_and_store(tmp_path: Path) -> tuple[McpSession, SettingsStore, AgentAccessService]:
    seed_index(tmp_path)
    db = tmp_path / "index.db"
    store = SettingsStore(Settings())
    access = build_access(db, store)
    store.save(enabled_settings())
    access.seen(EXAMPLE_AGENT, "1.0")
    access.approve(EXAMPLE_AGENT, allow_text=True, accepted_version=WARNING_VERSION)
    return build_session(db, access), store, access


def test_one_line_per_call_with_count_and_text_flag(
    session_and_store: tuple[McpSession, SettingsStore, AgentAccessService],
    caplog: pytest.LogCaptureFixture,
) -> None:
    session, _store, _access = session_and_store
    with caplog.at_level(logging.INFO, logger="docsearch"):
        session.handle(tool_call("search_documents", {"query": "scan"}, id=1))
        session.handle(tool_call("index_status", id=2))
    lines = _audit_lines(caplog)
    assert len(lines) == 2
    assert lines[0].startswith("agent call client=Example Agent tool=search_documents outcome=ok ")
    assert " count=1 " in lines[0]
    assert lines[0].endswith(" text=yes")
    assert lines[1].startswith("agent call client=Example Agent tool=index_status outcome=ok ")


def test_markers_in_query_and_tool_name_never_reach_any_log(
    session_and_store: tuple[McpSession, SettingsStore, AgentAccessService],
    caplog: pytest.LogCaptureFixture,
) -> None:
    session, _store, _access = session_and_store
    with caplog.at_level(logging.DEBUG):
        session.handle(tool_call("search_documents", {"query": "zqauditmarker"}, id=1))
        session.handle(tool_call("zqtoolmarker", {}, id=2))
    texts = [record.getMessage() for record in caplog.records]
    assert not any("zqauditmarker" in text for text in texts)
    assert not any("zqtoolmarker" in text for text in texts)
    lines = _audit_lines(caplog)
    assert any(" tool=unknown outcome=error " in line for line in lines)


def test_refused_call_is_audited_with_its_reason(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    seed_index(tmp_path)
    db = tmp_path / "index.db"
    session = build_session(db, build_access(db, SettingsStore(Settings())))
    with caplog.at_level(logging.INFO, logger="docsearch"):
        session.handle(tool_call("index_status", id=1))
    lines = _audit_lines(caplog)
    assert len(lines) == 1
    assert lines[0].startswith(
        "agent call client=Example Agent tool=index_status outcome=refused:agents_off count=0 ms="
    )
    assert lines[0].endswith(" text=no")


def test_missing_name_is_audited_as_no_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    seed_index(tmp_path)
    db = tmp_path / "index.db"
    session = build_session(db, build_access(db, SettingsStore(Settings())))
    with caplog.at_level(logging.INFO, logger="docsearch"):
        session.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "index_status",
                    "arguments": {},
                    "_meta": {
                        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                        "io.modelcontextprotocol/clientCapabilities": {},
                    },
                },
            }
        )
    assert any(
        "client=- tool=index_status outcome=refused:no_name" in line
        for line in _audit_lines(caplog)
    )


class _BoomTool:
    """A tool that fails with a message holding a marker: only its class name may be logged."""

    name = "boom_tool"
    description = "Fails on purpose."

    def input_schema(self) -> dict[str, object]:
        return {"type": "object", "properties": {}}

    def available(self, access: AgentAccess) -> bool:
        return True

    def run(self, arguments: object, access: AgentAccess) -> ToolResult:
        raise ValueError("zqfailmarker secret detail")


def test_failure_logs_the_class_name_only(
    session_and_store: tuple[McpSession, SettingsStore, AgentAccessService],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _session, _store, access = session_and_store
    session = McpSession(ToolRegistry([_BoomTool()]), access)
    with caplog.at_level(logging.INFO, logger="docsearch"):
        reply = session.handle(tool_call("boom_tool", id=1))
    body = reply["result"]
    assert isinstance(body, dict) and body["isError"] is True
    texts = [record.getMessage() for record in caplog.records]
    assert "agent tool failed: ValueError" in texts
    assert not any("zqfailmarker" in text for text in texts)
    assert any(" tool=boom_tool outcome=failed " in line for line in _audit_lines(caplog))
