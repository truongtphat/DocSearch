"""Who may use DocSearch through MCP, and whether they may see document text (M12-T01, D-086).

This is the one source of truth for the CLI, the app and the MCP server. The on/off switch and
the accepted warning version live in config ``[agents]``; the agent apps live in the
``agent_clients`` table. :meth:`AgentAccessService.decide` reads both on every call, so a revoke
or a switch-off in another process takes effect at the next call.

Client names and versions are sent by the agent app and are not proof of identity. Only names
are logged, and never versions, warning texts or anything else a client sends.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Final

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import cli_command, config_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import (
    ACTIVITY_LIMIT,
    WARNING_VERSION,
    AccessDecision,
    AgentAccess,
    AgentCall,
    AgentClient,
    AgentClientState,
    AgentRefusal,
)
from docsearch.index.agent_repository import AgentActivityRepository, AgentClientRepository
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.indexing import open_default_index, utc_now

MAX_NAME_LENGTH: Final = 200
MAX_VERSION_LENGTH: Final = 100

_LOG = logging.getLogger("docsearch.agents")

_REFUSAL_TEXTS: Final[dict[AgentRefusal, str]] = {
    AgentRefusal.AGENTS_OFF: (
        "DocSearch access for AI agents is off. Turn it on in DocSearch → Settings → "
        "Connected AI apps, or run: {program} mcp enable"
    ),
    AgentRefusal.WARNING_OUTDATED: (
        "The DocSearch warning about AI agents has changed. Read and accept it again in "
        "DocSearch → Settings → Connected AI apps, or run: {program} mcp enable"
    ),
    AgentRefusal.AGENT_PENDING: (
        "This agent app is waiting for approval. Open DocSearch → Settings → Connected AI apps, "
        'or run: {program} mcp approve "{name}"'
    ),
    AgentRefusal.AGENT_REVOKED: (
        "Access for this agent app was revoked. Approve it again in DocSearch → Settings → "
        'Connected AI apps, or run: {program} mcp approve "{name}"'
    ),
}


class AgentAccessError(DocSearchError):
    """An agent access change cannot be done. The message holds no document text."""


class WarningNotAcceptedError(AgentAccessError):
    """The accepted warning version is missing or is not the current WARNING_VERSION."""


class AgentClientNotFoundError(AgentAccessError):
    """No agent app with that name has connected yet."""


class InvalidAgentNameError(AgentAccessError):
    """The agent app name is empty after trimming, or longer than MAX_NAME_LENGTH."""


def refusal_message(refusal: AgentRefusal, name: str) -> str:
    """The plain English reason for a refused call. ``name`` fills in the text where needed;
    the command shown is the one the user can run on this PC (``cli_command``)."""
    return _REFUSAL_TEXTS[refusal].format(name=name, program=cli_command())


def save_default_settings(settings: Settings) -> None:
    """Write ``settings`` to the user's config file."""
    write_settings(settings, config_path())


def _clean_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise InvalidAgentNameError("the agent app name is empty")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidAgentNameError(
            f"the agent app name is longer than {MAX_NAME_LENGTH} characters"
        )
    return cleaned


def _require_warning(accepted_version: int | None) -> None:
    if accepted_version != WARNING_VERSION:
        raise WarningNotAcceptedError("the AI agent warning must be accepted")


def _must_get(repo: AgentClientRepository, name: str) -> AgentClient:
    client = repo.get(name)
    if client is None:
        raise AgentClientNotFoundError("no agent app with that name has connected")
    return client


class AgentAccessService:
    """Switch, approvals and access decisions. ``load``, ``save``, ``connect`` and ``clock``
    are injected so that tests can fake them."""

    def __init__(
        self,
        *,
        load: Callable[[], Settings] = load_settings,
        save: Callable[[Settings], None] = save_default_settings,
        connect: Callable[[], IndexConnection] = open_default_index,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._load = load
        self._save = save
        self._connect = connect
        self._clock = clock

    # --- the switch -------------------------------------------------------------------

    def enable(self, accepted_version: int | None) -> None:
        """Turn MCP access on. The warning version must be the current one."""
        _require_warning(accepted_version)
        settings = self._load()
        self._save(
            replace(
                settings,
                agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION),
            )
        )
        _LOG.info("AI agent access turned on")

    def disable(self) -> None:
        """Turn MCP access off. The accepted warning version is kept."""
        settings = self._load()
        self._save(replace(settings, agents=replace(settings.agents, enabled=False)))
        _LOG.info("AI agent access turned off")

    def is_enabled(self) -> bool:
        return self._load().agents.enabled

    def warning_current(self) -> bool:
        return self._load().agents.warning_version == WARNING_VERSION

    # --- agent apps -------------------------------------------------------------------

    def seen(self, name: str, version: str) -> AgentClient:
        """Record an agent app that connected. New apps are pending; known ones get a version."""
        key = _clean_name(name)
        label = version.strip()[:MAX_VERSION_LENGTH]
        now = self._clock()

        def record(repo: AgentClientRepository) -> AgentClient:
            is_new = repo.get(key) is None
            client = repo.record_seen(key, label, now)
            if is_new:
                _LOG.info("agent app first seen: %s", key)
            return client

        return self._write(record)

    def approve(self, name: str, *, allow_text: bool, accepted_version: int | None) -> AgentClient:
        """Approve a connected agent app, with or without document text."""
        _require_warning(accepted_version)
        key = _clean_name(name)
        now = self._clock()

        def approve_client(repo: AgentClientRepository) -> AgentClient:
            if not repo.approve(key, allow_text=allow_text, now=now):
                raise AgentClientNotFoundError("no agent app with that name has connected")
            return _must_get(repo, key)

        client = self._write(approve_client)
        _LOG.info("agent app approved: %s, text %s", key, "yes" if allow_text else "no")
        return client

    def revoke(self, name: str) -> AgentClient:
        """Revoke an agent app's access. Its text access is cleared too."""
        key = _clean_name(name)

        def revoke_client(repo: AgentClientRepository) -> AgentClient:
            if not repo.revoke(key):
                raise AgentClientNotFoundError("no agent app with that name has connected")
            return _must_get(repo, key)

        client = self._write(revoke_client)
        _LOG.info("agent app revoked: %s", key)
        return client

    def remove_text(self, name: str) -> AgentClient:
        """Keep an approved app's file details and take its text access away (M14-T17).

        It never gives access: an app that is pending or was revoked meanwhile stays as it is.
        """
        key = _clean_name(name)

        def clear_text(repo: AgentClientRepository) -> AgentClient:
            repo.remove_text(key)
            return _must_get(repo, key)

        client = self._write(clear_text)
        _LOG.info("agent app text access removed: %s", key)
        return client

    def clients(self) -> tuple[AgentClient, ...]:
        return self._read(lambda repo: repo.list_all())

    def decide(self, name: str) -> AccessDecision:
        """The access this agent app gets now. Settings and the database are read on every call."""
        key = _clean_name(name)
        agents = self._load().agents
        if not agents.enabled:
            return AccessDecision(AgentAccess.NONE, AgentRefusal.AGENTS_OFF)
        if agents.warning_version != WARNING_VERSION:
            return AccessDecision(AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)
        client = self._read(lambda repo: repo.get(key))
        if client is None or client.state is AgentClientState.PENDING:
            return AccessDecision(AgentAccess.NONE, AgentRefusal.AGENT_PENDING)
        if client.state is AgentClientState.REVOKED:
            return AccessDecision(AgentAccess.NONE, AgentRefusal.AGENT_REVOKED)
        access = AgentAccess.TEXT if client.text_allowed else AgentAccess.DETAILS
        return AccessDecision(access, None)

    def access_for(self, name: str) -> AgentAccess:
        return self.decide(name).access

    def touch(self, name: str) -> None:
        """Set the agent app's last-used time to now. An unknown name does nothing."""
        key = _clean_name(name)
        now = self._clock()
        self._write(lambda repo: repo.touch(key, now))

    # --- storage ----------------------------------------------------------------------

    def record_call(self, client: str, tool: str, allowed: bool) -> None:
        """Keep one tool call in the recent activity: time, client label, tool name, allowed.

        Only these four values are stored. The caller passes the cleaned label and ``unknown``
        for a tool name that is not registered.
        """
        call = AgentCall(at=self._clock(), client=client, tool=tool, allowed=allowed)
        self._in_unit(lambda uow: uow.activity.add(call))

    def recent_calls(self, limit: int = ACTIVITY_LIMIT) -> tuple[AgentCall, ...]:
        """The newest calls, newest first. Reads only; takes no write lock."""
        return self._with_connection(lambda conn: AgentActivityRepository(conn).newest(limit))

    def _in_unit[T](self, action: Callable[[UnitOfWork], T]) -> T:
        """Run ``action`` in one write transaction on a fresh connection."""
        conn = self._connect()
        try:
            with UnitOfWork(conn) as uow:
                return action(uow)
        finally:
            conn.close()

    def _write[T](self, action: Callable[[AgentClientRepository], T]) -> T:
        """Run ``action`` on the client table in one write transaction."""
        return self._in_unit(lambda uow: action(uow.agents))

    def _read[T](self, action: Callable[[AgentClientRepository], T]) -> T:
        return self._with_connection(lambda conn: action(AgentClientRepository(conn)))

    def _with_connection[T](self, action: Callable[[IndexConnection], T]) -> T:
        conn = self._connect()
        try:
            return action(conn)
        finally:
            conn.close()
