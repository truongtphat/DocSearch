"""``docsearch logs``: the newest entries of a day's log, or new lines as they arrive (M13-T20).

The command reads through ``LogService`` (D-101) and only formats the entries, as text lines or
``--json``. When no entry matches it exits 5 with a plain message on stderr (D-083). ``--follow``
prints the newest entries, then polls for new lines until Ctrl+C, which exits 0. ``--folder``
prints the log folder and nothing else. Log lines hold paths and reason codes, never document
text (D-007).
"""

from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Annotated, Any

import typer

from docsearch.cli.commands.invoices_filters import usage_error
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import JSON_SCHEMA_VERSION, ExitCode, print_json, print_status
from docsearch.common.paths import logs_dir
from docsearch.domain.log_entry import LogEntry, LogTail
from docsearch.services.log_parse import LevelFilter
from docsearch.services.logs import LogService

POLL_SECONDS = 1.0
EXTRA_INDENT = "    "


class LevelChoice(StrEnum):
    """The ``--level`` values; each maps to one ``LevelFilter``."""

    ALL = "all"
    WARNING = "warning"
    ERROR = "error"


_LEVEL_FILTER: dict[LevelChoice, LevelFilter] = {
    LevelChoice.ALL: "all",
    LevelChoice.WARNING: "warning",
    LevelChoice.ERROR: "error",
}


@dataclass(frozen=True, slots=True)
class Query:
    """What the command reads: one day, a level, and an optional text filter."""

    day: date
    level: LevelChoice
    contains: str | None


def register(app: typer.Typer) -> None:
    """Add the ``logs`` command to the root app."""
    app.command("logs")(logs)


def logs(
    ctx: typer.Context,
    *,
    day: Annotated[
        str | None,
        typer.Option("--day", metavar="YYYY-MM-DD", help="The day to read. Default: today."),
    ] = None,
    level: Annotated[
        str,
        typer.Option("--level", help="Entries to show: all, warning (and worse) or error."),
    ] = "all",
    lines: Annotated[
        int, typer.Option("--lines", help="How many of the newest entries to show (1 or more).")
    ] = 200,
    contains: Annotated[
        str | None,
        typer.Option("--contains", help="Only entries with this text (case is ignored)."),
    ] = None,
    follow: Annotated[
        bool,
        typer.Option(
            "--follow", help="After the newest entries, keep printing new lines (Ctrl+C)."
        ),
    ] = False,
    folder: Annotated[
        bool,
        typer.Option("--folder", help="Print the log folder and exit. Other options are ignored."),
    ] = False,
) -> None:
    """Show the newest entries of a day's log (default: today), or follow it."""
    if folder:
        typer.echo(str(logs_dir()))
        return
    cli = get_context(ctx)
    query = Query(day=_parse_day(day), level=_parse_level(level), contains=contains or None)
    if lines < 1:
        usage_error("--lines must be 1 or more.")
    service = load_container(ctx).logs
    if follow:
        _follow(service, query, lines, cli.as_json)
        return
    tail = service.tail(query.day, lines, _LEVEL_FILTER[query.level], query.contains)
    if cli.as_json:
        print_json(_tail_to_dict(query, tail))
    else:
        _print_text(tail.entries)
    if not tail.entries:
        print_status(f"No log entries for {query.day.isoformat()}.")
        raise typer.Exit(code=ExitCode.NO_RESULTS)


def _parse_level(text: str) -> LevelChoice:
    try:
        return LevelChoice(text)
    except ValueError:
        usage_error("--level must be all, warning or error.")


def _parse_day(text: str | None) -> date:
    if text is None:
        return date.today()
    try:
        return date.fromisoformat(text)
    except ValueError:
        usage_error("--day must be a date as YYYY-MM-DD.")


def _follow(service: LogService, query: Query, lines: int, as_json: bool) -> None:
    """Print the newest entries, then each new entry as it is written, until Ctrl+C (exit 0)."""
    emit: Callable[[Sequence[LogEntry]], None] = _json_lines if as_json else _print_text
    tail = service.tail(query.day, lines, _LEVEL_FILTER[query.level], query.contains)
    emit(tail.entries)
    with contextlib.suppress(KeyboardInterrupt):
        follow_entries(service, query, tail.end_offset, emit, keep_going=lambda: True)


def follow_entries(
    service: LogService,
    query: Query,
    offset: int,
    emit: Callable[[Sequence[LogEntry]], None],
    *,
    keep_going: Callable[[], bool],
    sleep: Callable[[float], None] | None = None,
) -> None:
    """Pass the entries written after ``offset`` to ``emit``; wait a second; repeat while
    ``keep_going`` returns True.

    ``sleep`` and ``keep_going`` are injected by the tests; the command runs until Ctrl+C.
    """
    pause = time.sleep if sleep is None else sleep
    while keep_going():
        tail = service.since(query.day, offset, _LEVEL_FILTER[query.level], query.contains)
        if tail.entries:
            emit(tail.entries)
        offset = tail.end_offset
        pause(POLL_SECONDS)


def _print_text(entries: Sequence[LogEntry]) -> None:
    for entry in entries:
        typer.echo(f"{entry.time:%Y-%m-%d %H:%M:%S} {entry.level} {entry.program} {entry.message}")
        for extra in entry.extra:
            typer.echo(f"{EXTRA_INDENT}{extra}")


def _json_lines(entries: Sequence[LogEntry]) -> None:
    """One JSON object per entry, one per line (``--follow --json``)."""
    for entry in entries:
        typer.echo(json.dumps(entry_to_dict(entry), ensure_ascii=False))


def entry_to_dict(entry: LogEntry) -> dict[str, Any]:
    """The keys of ``Logs: entry`` in docs/cli-json.md."""
    return {
        "time": entry.time.isoformat(),
        "pid": entry.pid,
        "program": entry.program,
        "level": entry.level,
        "logger": entry.logger,
        "message": entry.message,
        "extra": list(entry.extra),
    }


def _tail_to_dict(query: Query, tail: LogTail) -> dict[str, Any]:
    """The keys of ``Logs: output`` in docs/cli-json.md."""
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "day": query.day.isoformat(),
        "folder": str(logs_dir()),
        "level": query.level.value,
        "contains": query.contains,
        "entries": [entry_to_dict(entry) for entry in tail.entries],
        "end_offset": tail.end_offset,
    }
