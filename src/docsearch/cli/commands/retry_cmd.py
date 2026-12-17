"""``docsearch retry``: re-queue failed files, through the calls the Problems tab uses (M13-T18).

``docsearch retry PATH`` re-queues one failed file; ``docsearch retry --all`` re-queues every
failed file. The command checks the arguments, calls the status service and prints the count.
It never prints a path of another file and never document text.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from docsearch.cli.commands.invoices_filters import usage_error
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import call_or_exit, print_json
from docsearch.common.paths import cli_command
from docsearch.services.container import Container
from docsearch.services.status import StatusService


def register(app: typer.Typer) -> None:
    """Add the ``retry`` command to the root app."""
    app.command("retry")(retry)


def retry(
    ctx: typer.Context,
    path: Annotated[
        Path | None,
        typer.Argument(metavar="PATH", help="The failed file to re-queue. Give PATH or --all."),
    ] = None,
    all_files: Annotated[
        bool, typer.Option("--all", help="Re-queue every failed file. Give PATH or --all.")
    ] = False,
) -> None:
    """Re-queue a failed file (PATH), or every failed file (--all), for the next indexing run."""
    cli = get_context(ctx)
    _check_arguments(path, all_files)
    container = load_container(ctx)
    queued = call_or_exit(lambda: _queue(container, path))
    if cli.as_json:
        print_json({"queued": queued})
        return
    typer.echo(f"Queued {queued} file(s) for the next indexing run.")
    if queued > 0:
        typer.echo(f"Run: {cli_command()} index")


def _check_arguments(path: Path | None, all_files: bool) -> None:
    if path is None and not all_files:
        usage_error("Give a file PATH, or --all for every failed file.")
    if path is not None and all_files:
        usage_error("Give either a file PATH or --all, not both.")


def _queue(container: Container, path: Path | None) -> int:
    """Re-queue the given file, or every failed file when ``path`` is None; return the count."""
    if path is None:
        return container.status.retry_all()
    return _retry_one(container.status, path)


def _retry_one(status: StatusService, path: Path) -> int:
    problem = status.find_problem(path.absolute())
    if problem is None:
        usage_error(f"That file is not in the problem list. Run: {cli_command()} status")
    file_id = problem.file_id
    if file_id is None:
        usage_error(f"That file has no index row to retry; run {cli_command()} index")
    status.retry(file_id)
    return 1
