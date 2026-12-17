"""``docsearch status``: files by state, OCR progress, last run and failures (M3-T11).

The command reads one :class:`~docsearch.domain.status.StatusReport` from the status service
and only formats it. With no index yet it prints a friendly line and exits 0 (table mode) or
prints the empty report (``--json``).
"""

from __future__ import annotations

from typing import Any

import typer

from docsearch.cli.commands.index_cmd import summary_to_dict
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    JSON_SCHEMA_VERSION,
    call_or_exit,
    print_json,
    print_status,
    print_table,
)
from docsearch.domain.enums import FileKind
from docsearch.domain.status import OcrProgress, StatusReport

NO_INDEX_MESSAGE = "no index yet: run 'docsearch index FOLDER' to create it"
_RUN_ROWS: tuple[tuple[str, str], ...] = (
    ("Kind", "kind"),
    ("Started", "started"),
    ("Finished", "finished"),
    ("New", "new"),
    ("Changed", "changed"),
    ("Deleted", "deleted"),
    ("Moved", "moved"),
    ("Failed", "failed"),
)


def register(app: typer.Typer) -> None:
    """Add the ``status`` command to the root app."""
    app.command("status")(status)


def status(ctx: typer.Context) -> None:
    """Show the files by state, OCR progress, the last run and the failures by reason."""
    cli = get_context(ctx)
    container = load_container(ctx)
    report = call_or_exit(container.status.snapshot)
    if cli.as_json:
        print_json(report_to_dict(report))
    elif not report.indexed:
        print_status(NO_INDEX_MESSAGE)
    else:
        _print_report(report)


def _print_report(report: StatusReport) -> None:
    print_table(
        ["State", "Files"],
        [(state.value, count) for state, count in report.files_by_state.items()],
    )
    typer.echo("")
    _print_kinds(report)
    typer.echo("")
    _print_ocr(report.ocr)
    typer.echo("")
    _print_last_run(report)
    typer.echo("")
    _print_failures(report)


def _print_kinds(report: StatusReport) -> None:
    print_table(
        ["Type", "Files"],
        [
            (kind.value, report.files_by_kind.get(kind, 0))
            for kind in FileKind
            if kind is not FileKind.UNKNOWN or report.files_by_kind.get(kind, 0) > 0
        ],
    )
    typer.echo(f"Pages stored: {report.pages}")


def _print_ocr(ocr: OcrProgress) -> None:
    rows: list[tuple[str, object]] = [
        ("Pages done", ocr.done),
        ("Pages total", ocr.total),
        ("Running", ocr.running),
        ("Failed", ocr.failed),
        ("Paused", _yes_no(ocr.paused)),
    ]
    if ocr.unavailable is not None:
        rows.append(("OCR not available", ocr.unavailable))
    rows += [
        ("Pages per minute", _or_unknown(ocr.pages_per_minute)),
        ("ETA (seconds)", _or_unknown(ocr.eta_seconds)),
    ]
    print_table(["OCR", "Value"], rows)


def _print_last_run(report: StatusReport) -> None:
    if report.last_run is None:
        typer.echo("No indexing run yet.")
        return
    values = summary_to_dict(report.last_run)
    print_table(["Last run", "Value"], [(label, values[key]) for label, key in _RUN_ROWS])


def _print_failures(report: StatusReport) -> None:
    if not report.failures_by_reason:
        typer.echo("No failed files.")
        return
    print_table(
        ["Failure reason", "Failed paths"],
        [(reason.value, count) for reason, count in report.failures_by_reason.items()],
    )


def report_to_dict(report: StatusReport) -> dict[str, Any]:
    """The status report as JSON-ready data (counts, labels and the run summary; no paths)."""
    ocr = report.ocr
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "indexed": report.indexed,
        "files_by_state": {state.value: count for state, count in report.files_by_state.items()},
        "files_by_kind": {kind.value: count for kind, count in report.files_by_kind.items()},
        "pages": report.pages,
        "ocr": {
            "done": ocr.done,
            "total": ocr.total,
            "running": ocr.running,
            "failed": ocr.failed,
            "paused": ocr.paused,
            "pages_per_minute": ocr.pages_per_minute,
            "eta_seconds": ocr.eta_seconds,
            "unavailable": ocr.unavailable,
        },
        "last_run": None if report.last_run is None else summary_to_dict(report.last_run),
        "failures_by_reason": {
            reason.value: count for reason, count in report.failures_by_reason.items()
        },
    }


def _yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def _or_unknown(value: float | int | None) -> str:
    return "unknown" if value is None else str(value)
