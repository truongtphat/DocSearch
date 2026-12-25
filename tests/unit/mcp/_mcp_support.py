"""Helpers for the MCP tests (M12-T03): a synthetic index, an in-memory settings store, requests.

Every name here is invented ("Example Agent", "local-helper"); the index comes from the agent tool
seed, so no real document is involved.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Final

from docsearch.agent_tools import build_registry
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.mcp.limits import CallRateLimiter
from docsearch.mcp.protocol import (
    META_CAPABILITIES,
    META_CLIENT,
    META_VERSION,
    MODERN_VERSION,
)
from docsearch.mcp.session import McpSession
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService
from tests.unit.agent_tools._agent_seed import PACKS, ROOTS, connect_to, seed_index

EXAMPLE_AGENT: Final = "Example Agent"
EXAMPLE_VERSION: Final = "1.0"

Reply = dict[str, object]


class SettingsStore:
    """Holds the settings in memory; ``load`` and ``save`` plug into AgentAccessService."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def load(self) -> Settings:
        return self.settings

    def save(self, settings: Settings) -> None:
        self.settings = settings


def enabled_settings() -> Settings:
    """Settings with MCP switched on and the current warning accepted."""
    return Settings(agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION))


def modern(
    method: str,
    params: dict[str, object] | None = None,
    id: int = 1,
    client: str | None = EXAMPLE_AGENT,
    version: str = MODERN_VERSION,
) -> dict[str, object]:
    """A 2026-07-28 request: ``_meta`` carries the version, the capabilities and the client name."""
    meta: dict[str, object] = {META_VERSION: version, META_CAPABILITIES: {}}
    if client is not None:
        meta[META_CLIENT] = {"name": client, "version": EXAMPLE_VERSION}
    body: dict[str, object] = dict(params or {})
    body["_meta"] = meta
    return {"jsonrpc": "2.0", "id": id, "method": method, "params": body}


def tool_call(
    name: str,
    arguments: dict[str, object] | None = None,
    *,
    id: int = 1,
    client: str | None = EXAMPLE_AGENT,
) -> dict[str, object]:
    """A modern ``tools/call`` request."""
    params: dict[str, object] = {"name": name, "arguments": arguments or {}}
    return modern("tools/call", params, id=id, client=client)


def build_access(db: Path, store: SettingsStore) -> AgentAccessService:
    """The real access service over the synthetic index ``db`` and the settings store."""
    return AgentAccessService(load=store.load, save=store.save, connect=connect_to(db))


def build_session(
    db: Path,
    access: AgentAccessService,
    *,
    limiter: CallRateLimiter | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> McpSession:
    """A session over the three real tools on the synthetic index."""
    search = SearchService(Settings(), connect=connect_to(db), packs=PACKS)
    registry = build_registry(
        search=search,
        pages=PageTextService(connect=connect_to(db)),
        status=StatusService(connect=connect_to(db), exists=lambda: True),
        roots=ROOTS,
        invoices=InvoiceListService(connect_to(db), today=date.today, index_exists=lambda: True),
        contracts=ContractService(connect_to(db), index_exists=lambda: True),
    )
    return McpSession(registry, access, limiter=limiter, clock=clock)


def approved_access(tmp_path: Path, *, allow_text: bool = False) -> tuple[Path, AgentAccessService]:
    """A synthetic index in ``tmp_path``, MCP on, and Example Agent approved."""
    seed_index(tmp_path)
    db = tmp_path / "index.db"
    access = build_access(db, SettingsStore(enabled_settings()))
    access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
    access.approve(EXAMPLE_AGENT, allow_text=allow_text, accepted_version=WARNING_VERSION)
    return db, access


def approved_session(tmp_path: Path, *, allow_text: bool = False) -> McpSession:
    """A session whose client Example Agent is approved (details, or text when asked)."""
    db, access = approved_access(tmp_path, allow_text=allow_text)
    return build_session(db, access)


def result_of(reply: Reply | None) -> dict[str, object]:
    """The ``result`` object of a reply; fails the test when there is none."""
    assert reply is not None
    value = reply.get("result")
    assert isinstance(value, dict)
    return value


def error_of(reply: Reply | None) -> dict[str, object]:
    """The ``error`` object of a reply; fails the test when there is none."""
    assert reply is not None
    value = reply.get("error")
    assert isinstance(value, dict)
    return value
