"""Prompts and printed views of ``docsearch mcp`` (M12-T04).

Split from ``mcp_cmd`` to keep both modules small. Nothing here decides access: the functions
ask, print or shape a view of what the service returned.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from datetime import UTC, datetime

import typer

from docsearch.cli.output import print_table
from docsearch.common.paths import cli_command
from docsearch.domain.agent import AgentCall, AgentClient

WRAP_WIDTH = 88
TIME_FORMAT = "%Y-%m-%d %H:%M"
CLIENT_HEADERS = ("Name", "Version", "State", "Document text", "First seen", "Last used")
ACTIVITY_HEADERS = ("Time", "App", "Tool", "Access")


@dataclass(frozen=True, slots=True)
class ClientsView:
    """What ``mcp clients`` shows: the switch, the warning state and the agent apps."""

    enabled: bool
    warning_current: bool
    accepted_before: bool
    clients: tuple[AgentClient, ...]


def show_warning(text: str, *, err: bool) -> None:
    """Print a warning, wrapped, followed by a blank line."""
    typer.echo(textwrap.fill(text, width=WRAP_WIDTH), err=err)
    typer.echo("", err=err)


def is_yes(answer: str) -> bool:
    """Only ``yes`` (any case, spaces ignored) accepts."""
    return answer.strip().lower() == "yes"


def ask_yes(question: str, *, err: bool) -> bool:
    """Ask a question. End of input counts as no."""
    try:
        answer = typer.prompt(question, default="", show_default=False, err=err)
    except typer.Abort:
        return False
    return is_yes(answer)


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(UTC).isoformat()


def _local(value: datetime | None) -> str:
    return "-" if value is None else value.astimezone().strftime(TIME_FORMAT)


def client_dict(client: AgentClient) -> dict[str, object]:
    """The JSON shape of one agent app (``mcp clients --json``, approve and revoke)."""
    return {
        "name": client.name,
        "version": client.version_seen,
        "state": str(client.state),
        "text_allowed": client.text_allowed,
        "first_seen": _iso(client.first_seen),
        "approved_at": _iso(client.approved_at),
        "last_used": _iso(client.last_used),
    }


def print_clients_text(view: ClientsView) -> None:
    """The text view of ``mcp clients``."""
    typer.echo(f"AI agent access: {'on' if view.enabled else 'off'}")
    if not view.warning_current and (view.enabled or view.accepted_before):
        typer.echo(f"The warning changed: run {cli_command()} mcp enable again.")
    if not view.clients:
        typer.echo("No agent app has connected yet.")
        return
    rows = [
        [
            client.name,
            client.version_seen,
            str(client.state),
            "yes" if client.text_allowed else "no",
            _local(client.first_seen),
            _local(client.last_used),
        ]
        for client in view.clients
    ]
    print_table(CLIENT_HEADERS, rows)


def activity_dict(call: AgentCall) -> dict[str, object]:
    """The JSON shape of one recorded tool call (``mcp clients --activity --json``)."""
    return {"at": _iso(call.at), "client": call.client, "tool": call.tool, "allowed": call.allowed}


def print_activity_text(calls: tuple[AgentCall, ...]) -> None:
    """The text view of ``mcp clients --activity``: newest first, as the app shows them."""
    if not calls:
        typer.echo("No tool call has been recorded yet.")
        return
    rows = [
        [_local(call.at), call.client, call.tool, "allowed" if call.allowed else "blocked"]
        for call in calls
    ]
    print_table(ACTIVITY_HEADERS, rows)
