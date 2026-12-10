"""Per-invocation CLI context and the helpers every command uses to reach the container.

Kept apart from ``app.py`` so command modules can import these helpers without importing the
root app (which imports the command modules). ``app.py`` re-exports them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import typer

from docsearch.cli.output import ExitCode, print_error
from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings
from docsearch.services.container import Container, build_container
from docsearch.services.diagnostics import log_start


@dataclass(frozen=True, slots=True)
class CliContext:
    """Global options chosen on the command line, stored in ``ctx.obj`` by the root callback."""

    config_path: Path | None
    verbose: bool
    as_json: bool


def get_context(ctx: typer.Context) -> CliContext:
    """Return the global options of this invocation."""
    found = ctx.find_root().obj
    if not isinstance(found, CliContext):
        raise RuntimeError("root callback did not store a CliContext")
    return found


def load_container(ctx: typer.Context) -> Container:
    """Load settings from ``--config`` (or the default file) and build the container.

    A broken configuration prints the error on stderr and exits with ``ExitCode.CONFIG``.
    """
    cli = get_context(ctx)
    try:
        settings = load_settings(cli.config_path)
    except ConfigError as exc:
        print_error(str(exc))
        raise typer.Exit(code=ExitCode.CONFIG) from exc
    log_start("cli", settings, cli.config_path)
    return build_container(settings)
