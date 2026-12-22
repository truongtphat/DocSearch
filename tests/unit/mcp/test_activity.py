"""Recent tool calls as the tool server records them (M14-T17).

Only time, client label, tool name and allowed/blocked are kept. Markers placed in a tool name
and in arguments must never reach ``agent_activity``. A failing write never changes the reply.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

import pytest

from docsearch.mcp.limits import CallRateLimiter
from docsearch.mcp.session import McpSession
from docsearch.services.agent_access import AgentAccessService
from tests.unit.agent_tools._agent_seed import connect_to
from tests.unit.mcp._mcp_support import (
    EXAMPLE_VERSION,
    SettingsStore,
    approved_access,
    build_access,
    build_session,
    enabled_settings,
    tool_call,
)

MARKER: Final = "ZQX-CANARY-7731"
ACTIVITY_COLUMNS: Final = ["id", "at", "client", "tool", "allowed"]


def _rows(db: Path) -> list[tuple[object, ...]]:
    conn = sqlite3.connect(str(db))
    try:
        return [tuple(row) for row in conn.execute("SELECT * FROM agent_activity ORDER BY id")]
    finally:
        conn.close()


def _tool_allowed(db: Path) -> list[tuple[str, int]]:
    return [(str(row[3]), int(str(row[4]))) for row in _rows(db)]


def _approved(tmp_path: Path, *, allow_text: bool) -> tuple[Path, McpSession]:
    db, access = approved_access(tmp_path, allow_text=allow_text)
    return db, build_session(db, access)


def test_table_has_exactly_the_four_values_and_the_id(tmp_path: Path) -> None:
    db, _ = approved_access(tmp_path)
    conn = sqlite3.connect(str(db))
    try:
        columns = [str(row[1]) for row in conn.execute("PRAGMA table_info(agent_activity)")]
    finally:
        conn.close()
    assert columns == ACTIVITY_COLUMNS


def test_canary_markers_in_tool_name_and_arguments_are_never_stored(tmp_path: Path) -> None:
    db, session = _approved(tmp_path, allow_text=True)
    session.handle(tool_call(f"search_{MARKER}", {"query": MARKER, "limit": 3}))
    session.handle(tool_call("search_documents", {"query": MARKER}))
    session.handle(tool_call("read_page", {"document_id": MARKER, "page": 1}))
    conn = sqlite3.connect(str(db))
    try:
        dump = " ".join(
            str(value) for row in conn.execute("SELECT * FROM agent_activity") for value in row
        )
    finally:
        conn.close()
    assert MARKER not in dump
    assert _tool_allowed(db) == [("unknown", 0), ("search_documents", 1), ("read_page", 1)]


def test_details_app_calling_read_page_is_blocked(tmp_path: Path) -> None:
    db, session = _approved(tmp_path, allow_text=False)
    session.handle(tool_call("search_documents", {"query": "hop dong"}))
    session.handle(tool_call("read_page", {"document_id": 1, "page": 1}))
    assert _tool_allowed(db) == [("search_documents", 1), ("read_page", 0)]


def test_text_app_permitted_read_page_is_allowed(tmp_path: Path) -> None:
    db, session = _approved(tmp_path, allow_text=True)
    session.handle(tool_call("read_page", {"document_id": 1, "page": 1}))
    assert _tool_allowed(db) == [("read_page", 1)]


def test_pending_and_nameless_calls_are_blocked(tmp_path: Path) -> None:
    db, _ = approved_access(tmp_path)
    pending = build_access(db, SettingsStore(enabled_settings()))
    pending.seen("Pending Agent", EXAMPLE_VERSION)
    session = build_session(db, pending)
    session.handle(tool_call("search_documents", {"query": "x"}, client="Pending Agent"))
    session.handle(tool_call("search_documents", {"query": "x"}, client=None))
    rows = [(str(r[2]), str(r[3]), int(str(r[4]))) for r in _rows(db)]
    assert rows == [
        ("Pending Agent", "search_documents", 0),
        ("-", "search_documents", 0),
    ]


def test_store_keeps_only_the_newest_200_rows(tmp_path: Path) -> None:
    db, access = approved_access(tmp_path)
    for index in range(205):
        access.record_call(f"agent-{index}", "search_documents", True)
    assert len(_rows(db)) == 200
    calls = access.recent_calls()
    assert len(calls) == 200
    assert calls[0].client == "agent-204"
    assert calls[-1].client == "agent-5"


def test_recent_calls_are_newest_first_and_limited(tmp_path: Path) -> None:
    _, access = approved_access(tmp_path)
    access.record_call("first", "search_documents", True)
    access.record_call("second", "read_page", False)
    access.record_call("third", "unknown", False)
    calls = access.recent_calls(2)
    assert [(c.client, c.tool, c.allowed) for c in calls] == [
        ("third", "unknown", False),
        ("second", "read_page", False),
    ]


def test_a_run_of_rate_limited_calls_is_recorded_once(tmp_path: Path) -> None:
    now = [0.0]
    db, access = approved_access(tmp_path)
    limiter = CallRateLimiter(max_calls=1, window_seconds=10.0, clock=lambda: now[0])
    session = build_session(db, access, limiter=limiter, clock=lambda: now[0])
    session.handle(tool_call("search_documents", {"query": "a"}))  # passes
    session.handle(tool_call("search_documents", {"query": "b"}))  # limited: first of the run
    session.handle(tool_call("search_documents", {"query": "c"}))  # limited: not recorded
    session.handle(tool_call("search_documents", {"query": "d"}))  # limited: not recorded
    assert _tool_allowed(db) == [("search_documents", 1), ("search_documents", 0)]
    now[0] = 11.0
    session.handle(tool_call("search_documents", {"query": "e"}))  # passes again: recorded
    session.handle(tool_call("search_documents", {"query": "f"}))  # a new run: recorded once
    session.handle(tool_call("search_documents", {"query": "g"}))  # same run: not recorded
    assert _tool_allowed(db) == [
        ("search_documents", 1),
        ("search_documents", 0),
        ("search_documents", 1),
        ("search_documents", 0),
    ]


class _FailingWrites(AgentAccessService):
    def record_call(self, client: str, tool: str, allowed: bool) -> None:
        raise sqlite3.OperationalError("database is locked")


def test_a_failing_write_leaves_the_reply_identical(tmp_path: Path) -> None:
    db, access = approved_access(tmp_path)
    expected = build_session(db, access).handle(
        tool_call("search_documents", {"query": "hop dong"})
    )
    failing = _FailingWrites(
        load=SettingsStore(enabled_settings()).load,
        save=lambda settings: None,
        connect=connect_to(db),
    )
    reply = build_session(db, failing).handle(tool_call("search_documents", {"query": "hop dong"}))
    assert reply == expected


def test_a_failed_write_logs_the_exception_class_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    db, _ = approved_access(tmp_path)
    failing = _FailingWrites(
        load=SettingsStore(enabled_settings()).load,
        save=lambda settings: None,
        connect=connect_to(db),
    )
    with caplog.at_level("ERROR", logger="docsearch.mcp"):
        build_session(db, failing).handle(tool_call("search_documents", {"query": "x"}))
    messages = [record.getMessage() for record in caplog.records]
    assert "agent activity not recorded: OperationalError" in messages
    assert all("database is locked" not in message for message in messages)
