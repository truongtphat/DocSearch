"""``docsearch mcp``: run the MCP server and manage AI agent access (M12-T04, D-086, D-088).

Each command asks for consent when it needs it, makes one ``AgentAccessService`` call and prints
the result. No access rule lives here. ``--json`` output is on stdout; the warnings and prompts
go to stderr so the JSON stays valid.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, NoReturn

import typer

from docsearch.cli.commands.mcp_output import (
    ClientsView,
    activity_dict,
    ask_yes,
    client_dict,
    print_activity_text,
    print_clients_text,
    show_warning,
)
from docsearch.cli.context import CliContext, get_context
from docsearch.cli.output import ExitCode, call_or_exit, print_error, print_json
from docsearch.common.paths import cli_command
from docsearch.common.paths import config_path as default_config_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.domain.agent import CLOUD_WARNING, TEXT_WARNING, WARNING_VERSION
from docsearch.mcp.server import main as serve_stdio
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.agent_setup import (
    LaunchCommand,
    code_snippet,
    desktop_dict,
    running_launch_command,
    text_sections,
)

mcp_app = typer.Typer(
    name="mcp", help="Let AI agent apps search your documents (MCP).", no_args_is_help=True
)


class ClientChoice(StrEnum):
    """The setup snippet to print for ``docsearch mcp config --client``."""

    DESKTOP = "desktop"
    CODE = "code"
    GENERIC = "generic"
    ALL = "all"


def register(app: typer.Typer) -> None:
    """Add the ``mcp`` command group to the root app."""
    app.add_typer(mcp_app, name="mcp")


def access_service(cli: CliContext) -> AgentAccessService:
    """The access service that reads and writes the config file of this invocation."""
    path = cli.config_path
    return AgentAccessService(
        load=lambda: load_settings(path),
        save=lambda new: write_settings(new, path or default_config_path()),
    )


def _refuse() -> NoReturn:
    print_error("Nothing changed.")
    raise typer.Exit(code=ExitCode.FAILURE)


def _snapshot(service: AgentAccessService, cli: CliContext) -> ClientsView:
    return ClientsView(
        enabled=service.is_enabled(),
        warning_current=service.warning_current(),
        accepted_before=load_settings(cli.config_path).agents.warning_version > 0,
        clients=service.clients(),
    )


def _launch_for(cli: CliContext) -> LaunchCommand:
    """The command that starts this program's MCP server, with ``--config`` when given."""
    config = None if cli.config_path is None else cli.config_path.absolute()
    return running_launch_command(config)


# --- commands -----------------------------------------------------------------------------


@mcp_app.command("serve")
def serve(ctx: typer.Context) -> None:
    """Run the MCP server on stdin/stdout (started by the agent app)."""
    raise typer.Exit(code=serve_stdio(get_context(ctx).config_path))


@mcp_app.command("enable")
def enable(
    ctx: typer.Context,
    accept_warning: Annotated[
        bool, typer.Option("--accept-warning", help="Accept the warning without a prompt.")
    ] = False,
) -> None:
    """Turn AI agent access on after you read and accept the warning."""
    cli = get_context(ctx)
    show_warning(CLOUD_WARNING, err=cli.as_json)
    if not accept_warning and not ask_yes("Type yes to turn on AI agent access", err=cli.as_json):
        print_error("AI agent access stays off.")
        raise typer.Exit(code=ExitCode.FAILURE)
    service = access_service(cli)
    call_or_exit(lambda: service.enable(WARNING_VERSION))
    if cli.as_json:
        print_json({"enabled": True})
    else:
        typer.echo(
            f"AI agent access is on. Agent apps must still be approved: {cli_command()} mcp clients"
        )


@mcp_app.command("disable")
def disable(ctx: typer.Context) -> None:
    """Turn AI agent access off. Approved agent apps keep their approval."""
    cli = get_context(ctx)
    call_or_exit(access_service(cli).disable)
    if cli.as_json:
        print_json({"enabled": False})
    else:
        typer.echo("AI agent access is off.")


@mcp_app.command("clients")
def clients(
    ctx: typer.Context,
    activity: Annotated[
        bool,
        typer.Option(
            "--activity",
            help="Show the recent tool calls, newest first, instead of the apps.",
        ),
    ] = False,
) -> None:
    """List the agent apps that connected, with their approval state."""
    cli = get_context(ctx)
    service = access_service(cli)
    if activity:
        calls = call_or_exit(service.recent_calls)
        if cli.as_json:
            print_json({"activity": [activity_dict(call) for call in calls]})
        else:
            print_activity_text(calls)
        return
    view = call_or_exit(lambda: _snapshot(service, cli))
    if cli.as_json:
        print_json(
            {
                "enabled": view.enabled,
                "warning_current": view.warning_current,
                "clients": [client_dict(client) for client in view.clients],
            }
        )
    else:
        print_clients_text(view)


@mcp_app.command("approve")
def approve(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(help="The agent app name, as shown by mcp clients.")],
    allow_text: Annotated[
        bool, typer.Option("--allow-text", help="Also let the app receive document text.")
    ] = False,
    accept_warning: Annotated[
        bool, typer.Option("--accept-warning", help="Accept the warnings without prompts.")
    ] = False,
) -> None:
    """Approve a connected agent app, with file details or with document text too."""
    cli = get_context(ctx)
    err = cli.as_json
    show_warning(CLOUD_WARNING, err=err)
    if not accept_warning and not ask_yes(f"Type yes to approve {name}", err=err):
        _refuse()
    if allow_text:
        show_warning(TEXT_WARNING, err=err)
        if not accept_warning and not ask_yes(
            f"Type yes to allow document text for {name}", err=err
        ):
            _refuse()
    service = access_service(cli)
    client = call_or_exit(
        lambda: service.approve(name, allow_text=allow_text, accepted_version=WARNING_VERSION)
    )
    if cli.as_json:
        print_json(client_dict(client))
        return
    scope = "file details and document text" if allow_text else "file details only"
    typer.echo(f"Approved {client.name}: {scope}.")
    if not call_or_exit(service.is_enabled):
        typer.echo(f"AI agent access is still off: run {cli_command()} mcp enable.")


@mcp_app.command("revoke")
def revoke(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(help="The agent app name, as shown by mcp clients.")],
) -> None:
    """Revoke an agent app's access, including its document text access."""
    cli = get_context(ctx)
    client = call_or_exit(lambda: access_service(cli).revoke(name))
    if cli.as_json:
        print_json(client_dict(client))
    else:
        typer.echo(f"Revoked {client.name}.")


@mcp_app.command("config")
def config(
    ctx: typer.Context,
    client: Annotated[
        ClientChoice, typer.Option("--client", help="Which setup snippet to print.")
    ] = ClientChoice.ALL,
) -> None:
    """Print the setup snippets for Claude Desktop, Claude Code and other MCP clients."""
    cli = get_context(ctx)
    cmd = _launch_for(cli)
    if cli.as_json:
        print_json(
            {
                "command": cmd.command,
                "args": list(cmd.args),
                "claude_desktop": desktop_dict(cmd),
                "claude_code": code_snippet(cmd),
            }
        )
        return
    for section in text_sections(cmd, client):
        typer.echo(section)
    program = cli_command()
    typer.echo(f"Then approve the app: {program} mcp clients, {program} mcp approve <name>.")
