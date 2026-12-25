"""Output helpers for commands: JSON and table on stdout, messages and errors on stderr.

Data goes to stdout, progress and errors go to stderr, so ``--json`` stdout is always pure
JSON. Tables are plain aligned text with no colour codes.
"""

from __future__ import annotations

import enum
import json
import logging
from collections.abc import Callable, Sequence

import typer

from docsearch.common.errors import ConfigError, DocSearchError, RootOfflineError


class ExitCode(enum.IntEnum):
    """Process exit codes. Stable: scripts depend on them.

    NO_RESULTS (5) means a search found nothing (D-083); it is not an error.
    """

    OK = 0
    FAILURE = 1
    USAGE = 2
    CONFIG = 3
    OFFLINE = 4
    NO_RESULTS = 5


JSON_SCHEMA_VERSION = 1  # of the --json output of search and status; see docs/cli-json.md
# Of the --json output of ``invoices list`` (M15-T14: the rows gained the source and the ref).
INVOICES_SCHEMA_VERSION = 2
_COLUMN_GAP = "  "

log = logging.getLogger("docsearch.cli")


def print_json(data: object) -> None:
    """Write ``data`` as indented UTF-8-friendly JSON to stdout."""
    typer.echo(json.dumps(data, ensure_ascii=False, indent=2))


def _cell_text(value: object) -> str:
    return "" if value is None else str(value)


def _column_widths(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[int]:
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    return widths


def _format_line(cells: Sequence[str], widths: Sequence[int]) -> str:
    return _COLUMN_GAP.join(cell.ljust(width) for cell, width in zip(cells, widths, strict=True))


def print_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> None:
    """Print headers, a dash rule and the rows as left-aligned columns on stdout."""
    text_rows = [[_cell_text(cell) for cell in row] for row in rows]
    widths = _column_widths(headers, text_rows)
    typer.echo(_format_line(headers, widths).rstrip())
    typer.echo(_COLUMN_GAP.join("-" * width for width in widths))
    for row in text_rows:
        typer.echo(_format_line(row, widths).rstrip())


def print_error(message: str) -> None:
    """Write ``error: <message>`` to stderr."""
    typer.echo(f"error: {message}", err=True)


def print_status(message: str) -> None:
    """Write a progress or information line to stderr only."""
    typer.echo(message, err=True)


def exit_code_for(exc: DocSearchError) -> ExitCode:
    """Map an error to the exit code scripts see."""
    if isinstance(exc, ConfigError):
        return ExitCode.CONFIG
    if isinstance(exc, RootOfflineError):
        return ExitCode.OFFLINE
    return ExitCode.FAILURE


def call_or_exit[T](action: Callable[[], T]) -> T:
    """Run ``action``. A ``DocSearchError`` is printed as one line and becomes a Typer exit.

    The log gets the error with its traceback (M10-T07), so a problem on another PC can be traced.
    """
    try:
        return action()
    except DocSearchError as exc:
        log.error("command failed: %s", exc, exc_info=True)
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc
