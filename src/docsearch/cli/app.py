"""Typer root app: global options, command registration and the console entry point.

Importing this module has no side effects (no logging, no file access). Logging to the app
data folder starts when a command runs (M10-T07); ``--verbose`` adds debug lines. A new
command module adds one line to ``_COMMANDS``.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from docsearch.cli.commands import (
    accuracy_cmd,
    config_cmd,
    contracts_cmd,
    control_cmd,
    extract_archives_cmd,
    fields_cmd,
    index_cmd,
    invoices_cmd,
    logs_cmd,
    mcp_cmd,
    open_cmd,
    retry_cmd,
    search_cmd,
    status_cmd,
    survey_cmd,
)
from docsearch.cli.context import CliContext, get_context, load_container
from docsearch.common.logging import log_uncaught_errors, setup_logging
from docsearch.common.paths import logs_dir

__all__ = ["CliContext", "app", "configure_utf8", "get_context", "load_container", "main"]

log = logging.getLogger("docsearch.cli")

app = typer.Typer(name="docsearch", no_args_is_help=True, add_completion=False)

_COMMANDS: tuple[Callable[[typer.Typer], None], ...] = (
    config_cmd.register,
    accuracy_cmd.register,
    survey_cmd.register,
    index_cmd.register,
    search_cmd.register,
    open_cmd.register,
    status_cmd.register,
    control_cmd.register,
    retry_cmd.register,
    extract_archives_cmd.register,
    mcp_cmd.register,
    invoices_cmd.register,
    contracts_cmd.register,
    fields_cmd.register,
    logs_cmd.register,
)


@app.callback()
def root(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            envvar="DOCSEARCH_CONFIG",
            help="Path of config.toml. Default: the file in the app data folder.",
        ),
    ] = None,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Write debug messages to the log file.")
    ] = False,
    as_json: Annotated[
        bool, typer.Option("--json", help="Print machine-readable JSON on stdout.")
    ] = False,
) -> None:
    """DocSearch: offline search over your PDF and Word files."""
    setup_logging(logs_dir(), level=logging.DEBUG if verbose else logging.INFO)
    # Only the command name: its arguments may hold search words.
    log.info("command: %s", ctx.invoked_subcommand)
    ctx.obj = CliContext(config_path=config, verbose=verbose, as_json=as_json)


for _register in _COMMANDS:
    _register(app)


def configure_utf8(*streams: object) -> None:
    """Switch each stream that supports ``reconfigure`` to UTF-8 so Vietnamese prints."""
    for stream in streams:
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")


def main() -> None:
    """Console entry point (``docsearch``)."""
    configure_utf8(sys.stdout, sys.stderr)
    log_uncaught_errors()
    try:
        app()
    except Exception:
        log.critical("command stopped by an unexpected error", exc_info=True)
        raise
