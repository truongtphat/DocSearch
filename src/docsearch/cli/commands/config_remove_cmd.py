"""``docsearch config remove-folder PATH [--yes]``: stop watching a folder (M14-T24).

The folder leaves the config and its documents leave the index, through the same service the
app uses. Nothing on the disk is touched. Refusals (not a watched folder, a running indexer,
``--json`` without ``--yes``) come before anything is written.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Annotated, Any

import typer

from docsearch.cli.commands.index_cmd import INDEXER_RUNNING
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    call_or_exit,
    exit_code_for,
    print_error,
    print_json,
    print_status,
)
from docsearch.common.errors import ConfigError, DocSearchError
from docsearch.common.folder_match import path_key
from docsearch.common.paths import config_path
from docsearch.config.loader import write_settings
from docsearch.services.container import Container
from docsearch.services.folder_removal import RemovalReport
from docsearch.services.nightly import indexer_is_running
from docsearch.services.status import default_index_exists

_NOT_WATCHED = "not a watched folder: {path} (see docsearch config show)"
_NEEDS_YES = "--json needs --yes: the question cannot be asked in JSON output"
_CONFIRM = (
    "Stop watching {path}? Its documents leave the search results. "
    "The files on the disk are not touched."
)
_CANCELLED = "nothing was removed"


def add_remove_folder(config_app: typer.Typer) -> None:
    """Add the ``remove-folder`` command to the ``config`` group."""
    config_app.command("remove-folder")(remove_folder)


def remove_folder(
    ctx: typer.Context,
    path: Annotated[Path, typer.Argument(help="The watched folder to stop watching.")],
    yes: Annotated[bool, typer.Option("--yes", help="Do not ask first.")] = False,
) -> None:
    """Stop watching a folder: its documents leave the index; no file is touched."""
    cli = get_context(ctx)
    if cli.as_json and not yes:
        print_error(_NEEDS_YES)
        raise typer.Exit(code=ExitCode.USAGE)
    container = load_container(ctx)
    folder = _watched_folder(container, path)
    if not yes and not typer.confirm(_CONFIRM.format(path=folder), default=False):
        print_status(_CANCELLED)
        return
    if default_index_exists() and call_or_exit(indexer_is_running):
        # Same refusal as `docsearch index`: the config is not written while the app indexes.
        # No index file means no indexer and nothing to remove: the check must not create one.
        print_error(INDEXER_RUNNING)
        raise typer.Exit(code=ExitCode.FAILURE)
    kept = tuple(root for root in container.settings.roots if root != folder)
    _write_config(ctx, container, kept)
    report = _remove(container, folder, kept)
    if cli.as_json:
        print_json(report_to_dict(folder, report))
    else:
        print_status(f"removed {folder}: {report.files} document(s) left the search results")


def _watched_folder(container: Container, path: Path) -> Path:
    """The configured root that is ``path`` (compared on its parts); usage error when none is."""
    wanted = path_key(path)
    for root in container.settings.roots:
        if path_key(root) == wanted:
            return root
    print_error(_NOT_WATCHED.format(path=path))
    raise typer.Exit(code=ExitCode.USAGE)


def _write_config(ctx: typer.Context, container: Container, kept: tuple[Path, ...]) -> None:
    """Write the config of ``--config`` (or the default file) with the folder gone."""
    cli = get_context(ctx)
    target = cli.config_path if cli.config_path is not None else config_path()
    try:
        write_settings(replace(container.settings, roots=kept), target)
    except ConfigError as exc:
        print_error(str(exc))
        raise typer.Exit(code=ExitCode.CONFIG) from exc


def _remove(container: Container, folder: Path, kept: tuple[Path, ...]) -> RemovalReport:
    try:
        return container.folder_removal.remove((folder,), kept)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc


def report_to_dict(folder: Path, report: RemovalReport) -> dict[str, Any]:
    """The result as JSON-ready data: the folder and the number of files that left the index."""
    return {"folder": folder.as_posix(), "files": report.files}
