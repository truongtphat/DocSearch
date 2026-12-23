"""``docsearch index``: bring the index in line with the source folders (M2-T11).

The command parses arguments, shows one progress line and prints the run summary. The counts
come from :class:`~docsearch.domain.models.RunSummary` returned by the indexing service.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    call_or_exit,
    exit_code_for,
    print_error,
    print_json,
    print_status,
    print_table,
)
from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.services.container import Container
from docsearch.services.daemon import build_indexer_daemon
from docsearch.services.indexing import IndexingService
from docsearch.services.nightly import indexer_is_running, run_nightly_pass
from docsearch.services.status import OCR_PAUSED_NOTICE

_NO_ROOTS = "no roots: pass folders or set roots in the config"
_DAEMON_AND_SCHEDULED = "use either --daemon or --scheduled, not both"
INDEXER_RUNNING = (
    "the DocSearch app is indexing now: click Update now in the app, or choose"
    " 'Quit and stop indexing' in its tray menu and run this command again"
)
_COUNT_ROWS: tuple[tuple[str, str], ...] = (
    ("New", "new"),
    ("Changed", "changed"),
    ("Touched", "touched"),
    ("Deleted", "deleted"),
    ("Moved", "moved"),
    ("Failed", "failed"),
)


def register(app: typer.Typer) -> None:
    """Add the ``index`` command to the root app."""
    app.command("index")(index)


def index(
    ctx: typer.Context,
    roots: Annotated[
        list[Path] | None,
        typer.Argument(help="Folders to index. Default: the roots set in the config."),
    ] = None,
    daemon: Annotated[
        bool,
        typer.Option(
            "--daemon",
            help="Run the indexer loop until the control key 'daemon' is set to stop.",
        ),
    ] = False,
    scheduled: Annotated[
        bool,
        typer.Option(
            "--scheduled",
            help="Nightly check from the scheduled task: one quiet pass, no prompts.",
        ),
    ] = False,
) -> None:
    """Index new, changed, moved and deleted files in the source folders."""
    cli = get_context(ctx)
    container = load_container(ctx)
    chosen = tuple(roots) if roots else container.settings.roots
    if not chosen:
        print_error(_NO_ROOTS)
        raise typer.Exit(code=ExitCode.USAGE)
    if daemon and scheduled:
        print_error(_DAEMON_AND_SCHEDULED)
        raise typer.Exit(code=ExitCode.USAGE)
    if scheduled:
        _run_scheduled(container, chosen)
        return
    if daemon:
        _run_daemon(container, chosen)
        return
    if call_or_exit(indexer_is_running):
        # Two indexers writing the same new files clashed on a second PC (M10-T08).
        print_error(INDEXER_RUNNING)
        raise typer.Exit(code=ExitCode.FAILURE)
    if not cli.as_json:
        print_status("indexing ...")
    summary = _run_index(container.indexing, chosen)
    if cli.as_json:
        print_json(summary_to_dict(summary))
    else:
        _print_summary(summary)
    _run_fields(container, cli.as_json)
    _print_pause_notice(container)


def _run_scheduled(container: Container, roots: Sequence[Path]) -> None:
    """The nightly task's pass: silent on success, even when some files failed (M6-T03)."""
    try:
        run_nightly_pass(container, roots)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc


def _run_daemon(container: Container, roots: Sequence[Path]) -> None:
    """Loop over both passes until the GUI (or anyone) writes ``stop`` to the control table."""
    daemon = build_indexer_daemon(container, roots)
    try:
        daemon.run()
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc


def _run_fields(container: Container, as_json: bool) -> None:
    """Pass 3 after the scan and OCR: one line of counts, and nothing when no reader exists."""
    if not container.fields.enabled:
        return
    counts = call_or_exit(container.fields.run)
    if not as_json:
        print_status(
            f"fields: {counts.read:,} files looked at, {counts.records:,} records,"
            f" {counts.failed:,} failed"
        )


def _print_pause_notice(container: Container) -> None:
    """Say so on stderr when OCR is paused and pages are still waiting for it."""
    ocr = call_or_exit(container.status.snapshot).ocr
    if ocr.paused and ocr.remaining > 0:
        print_status(OCR_PAUSED_NOTICE)


def _run_index(service: IndexingService, roots: Sequence[Path]) -> RunSummary:
    try:
        return service.run(RunKind.MANUAL, roots=roots)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc


def _print_summary(summary: RunSummary) -> None:
    rows: list[tuple[str, object]] = [
        (label, getattr(summary, field)) for label, field in _COUNT_ROWS
    ]
    print_table(["Measure", "Value"], rows)
    print_status(f"index run took {_seconds(summary):.2f} s")


def _seconds(summary: RunSummary) -> float:
    if summary.finished is None:
        return 0.0
    return (summary.finished - summary.started).total_seconds()


def summary_to_dict(summary: RunSummary) -> dict[str, Any]:
    """The run summary as JSON-ready data (no paths: the counts only)."""
    return {
        "kind": str(summary.kind),
        "started": _iso(summary.started),
        "finished": _iso(summary.finished),
        **{field: getattr(summary, field) for _, field in _COUNT_ROWS},
    }


def _iso(moment: datetime | None) -> str | None:
    return None if moment is None else moment.isoformat()
