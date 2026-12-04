"""``docsearch pause`` and ``docsearch resume``: change the OCR run state (M3-T11).

Both commands only pick the service call and print the state that is now stored. Repeating a
command is harmless. Starting and stopping the worker pool itself is done by ``index``.
"""

from __future__ import annotations

from collections.abc import Callable

import typer

from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import call_or_exit, print_json
from docsearch.jobs.control import OcrRunState
from docsearch.services.container import Container


def register(app: typer.Typer) -> None:
    """Add the ``pause`` and ``resume`` commands to the root app."""
    app.command("pause")(pause)
    app.command("resume")(resume)


def pause(ctx: typer.Context) -> None:
    """Stop OCR workers from claiming new pages. Pages already running finish first."""
    _change(ctx, lambda container: container.status.pause_ocr())


def resume(ctx: typer.Context) -> None:
    """Let OCR workers claim pages again after a pause."""
    _change(ctx, lambda container: container.status.resume_ocr())


def _change(ctx: typer.Context, action: Callable[[Container], OcrRunState]) -> None:
    cli = get_context(ctx)
    container = load_container(ctx)
    state = call_or_exit(lambda: action(container))
    if cli.as_json:
        print_json({"ocr_state": str(state)})
    else:
        typer.echo(f"OCR state: {state}")
