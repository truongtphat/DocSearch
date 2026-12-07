"""``docsearch open N``: open hit N of the last search (M2-T11).

The hit comes from the results cache written by ``docsearch search``. A PDF opens at its page in
your default PDF program (SumatraPDF or a browser), otherwise the file opens. ``--folder`` selects
the file in Explorer instead. A file that has moved or been deleted exits with code 1 and asks
for an index run.
"""

from __future__ import annotations

from typing import Annotated, Any

import typer

from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import ExitCode, exit_code_for, print_error, print_json, print_status
from docsearch.common.errors import DocSearchError
from docsearch.search.results_cache import ResultsCacheError
from docsearch.services.opening import OpenedFile, OpenService


def register(app: typer.Typer) -> None:
    """Add the ``open`` command to the root app."""
    app.command("open")(open_hit)


def open_hit(
    ctx: typer.Context,
    number: Annotated[
        int, typer.Argument(min=1, help="Hit number from the last search (1, 2, 3 ...).")
    ],
    in_folder: Annotated[
        bool,
        typer.Option("--folder", help="Show the file in Explorer instead of opening it."),
    ] = False,
) -> None:
    """Open a hit of the last search in its viewer, at its page."""
    cli = get_context(ctx)
    container = load_container(ctx)
    opened = _run_open(container.opening, number, in_folder)
    if cli.as_json:
        print_json(opened_to_dict(opened))
    else:
        print_status(_message(opened, in_folder))


def _run_open(service: OpenService, number: int, in_folder: bool) -> OpenedFile:
    try:
        return service.open_result(number, in_folder=in_folder)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=_open_exit_code(exc)) from exc


def _open_exit_code(exc: DocSearchError) -> ExitCode:
    if isinstance(exc, ResultsCacheError):
        return ExitCode.USAGE
    return exit_code_for(exc)


def _message(opened: OpenedFile, in_folder: bool) -> str:
    if in_folder:
        return f"showed in Explorer: {opened.path.name}"
    return f"opened {opened.path.name} at page {opened.page} with {opened.viewer}"


def opened_to_dict(opened: OpenedFile) -> dict[str, Any]:
    """What was opened, as JSON-ready data."""
    return {"path": str(opened.path), "page": opened.page, "viewer": opened.viewer}
