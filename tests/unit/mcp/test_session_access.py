"""Access on every call, with the real AgentAccessService over a synthetic index (M12-T03).

Refusals are tool errors with the plain reason. Settings and approvals are read on every call,
so a revoke or a switch-off between two calls takes effect at the second call.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest

from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.mcp.calls import NO_NAME_MESSAGE
from docsearch.mcp.session import McpSession
from docsearch.services.agent_access import AgentAccessService
from tests.unit.agent_tools._agent_seed import seed_index
from tests.unit.mcp._mcp_support import (
    EXAMPLE_AGENT,
    SettingsStore,
    build_access,
    build_session,
    enabled_settings,
    modern,
    result_of,
    tool_call,
)


@dataclass
class World:
    db: Path
    store: SettingsStore
    access: AgentAccessService
    ids: dict[str, int]


@pytest.fixture
def world(tmp_path: Path) -> World:
    ids = seed_index(tmp_path)
    db = tmp_path / "index.db"
    store = SettingsStore(Settings())
    return World(db, store, build_access(db, store), ids)


def _approve(world: World, *, allow_text: bool) -> None:
    world.store.save(enabled_settings())
    world.access.seen(EXAMPLE_AGENT, "1.0")
    world.access.approve(EXAMPLE_AGENT, allow_text=allow_text, accepted_version=WARNING_VERSION)


def _call(
    session: McpSession,
    name: str,
    arguments: dict[str, object] | None = None,
    *,
    client: str | None = EXAMPLE_AGENT,
) -> dict[str, object]:
    return result_of(session.handle(tool_call(name, arguments, client=client)))


def _error_text(body: dict[str, object]) -> str:
    assert body["isError"] is True
    return str(cast("dict[str, object]", body["structuredContent"])["error"])


def _tool_names(session: McpSession) -> list[str]:
    reply = session.handle(modern("tools/list"))
    tools = cast("list[dict[str, object]]", result_of(reply)["tools"])
    return [str(tool["name"]) for tool in tools]


def test_mcp_off_refuses_with_the_enable_hint(world: World) -> None:
    session = build_session(world.db, world.access)
    assert "docsearch mcp enable" in _error_text(_call(session, "index_status"))


def test_mcp_off_lists_only_the_file_details_tools(world: World) -> None:
    session = build_session(world.db, world.access)
    assert _tool_names(session) == [
        "search_documents",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]


def test_pending_app_gets_the_approve_hint(world: World) -> None:
    world.store.save(enabled_settings())
    session = build_session(world.db, world.access)
    assert "docsearch mcp approve" in _error_text(_call(session, "index_status"))


def test_outdated_warning_is_refused_with_the_warning_hint(world: World) -> None:
    _approve(world, allow_text=False)
    world.store.save(Settings(agents=AgentSettings(enabled=True, warning_version=0)))
    session = build_session(world.db, world.access)
    assert "has changed" in _error_text(_call(session, "index_status"))


def test_approved_details_hide_and_refuse_read_page(world: World) -> None:
    _approve(world, allow_text=False)
    session = build_session(world.db, world.access)
    assert "read_page" not in _tool_names(session)
    body = _call(session, "read_page", {"document_id": world.ids["hd"], "page": 1})
    assert _error_text(body) == "unknown tool: read_page"


def test_approved_text_lists_and_runs_read_page(world: World) -> None:
    _approve(world, allow_text=True)
    session = build_session(world.db, world.access)
    assert "read_page" in _tool_names(session)
    body = _call(session, "read_page", {"document_id": world.ids["hd"], "page": 1})
    assert body["isError"] is False
    assert "Hop dong thue nha mau" in json.dumps(body["structuredContent"], ensure_ascii=False)


def test_revoke_between_two_calls_refuses_the_second(world: World) -> None:
    _approve(world, allow_text=False)
    session = build_session(world.db, world.access)
    assert _call(session, "index_status")["isError"] is False
    world.access.revoke(EXAMPLE_AGENT)
    text = _error_text(_call(session, "index_status"))
    assert "was revoked" in text
    assert "docsearch mcp approve" in text


def test_switch_off_between_two_calls_refuses_the_second(world: World) -> None:
    _approve(world, allow_text=False)
    session = build_session(world.db, world.access)
    assert _call(session, "index_status")["isError"] is False
    world.store.save(Settings())
    assert "docsearch mcp enable" in _error_text(_call(session, "index_status"))


def test_missing_client_name_gets_the_no_name_message(world: World) -> None:
    world.store.save(enabled_settings())
    session = build_session(world.db, world.access)
    assert _error_text(_call(session, "index_status", client=None)) == NO_NAME_MESSAGE


def test_seen_runs_once_per_name_and_version(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.store.save(enabled_settings())
    session = build_session(world.db, world.access)
    seen_pairs: list[tuple[str, str]] = []
    original = world.access.seen

    def spy(name: str, version: str) -> object:
        seen_pairs.append((name, version))
        return original(name, version)

    monkeypatch.setattr(world.access, "seen", spy)
    for request_id in (1, 2, 3):
        session.handle(modern("tools/list", id=request_id))
        session.handle(tool_call("index_status", id=request_id))
    assert seen_pairs == [(EXAMPLE_AGENT, "1.0")]


def test_touch_runs_only_for_allowed_calls(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    session = build_session(world.db, world.access)
    touched: list[str] = []
    original = world.access.touch

    def spy(name: str) -> None:
        touched.append(name)
        original(name)

    monkeypatch.setattr(world.access, "touch", spy)
    _call(session, "index_status")
    assert touched == []
    _approve(world, allow_text=False)
    assert _call(session, "index_status")["isError"] is False
    assert touched == [EXAMPLE_AGENT]
