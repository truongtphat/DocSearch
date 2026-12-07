"""``docsearch extract-archives``: show the archive plan, confirm, extract and summarise (M9-T09).

The command parses arguments, asks for confirmation, shows progress and prints. Every number
comes from :class:`~docsearch.domain.archives.ArchivePlan` and
:class:`~docsearch.domain.archives.ArchiveRunSummary` returned by ``ArchiveService``.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from docsearch.cli.context import CliContext, get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    call_or_exit,
    print_error,
    print_json,
    print_table,
)
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
    PlanAction,
)
from docsearch.domain.enums import FailureReason

_NO_ROOTS = "no roots: pass folders or set roots in the config"
_JSON_NEEDS_YES = "--json cannot ask for confirmation: pass --yes, or use --dry-run"
_ACTION_LABELS: dict[PlanAction, str] = {
    PlanAction.EXTRACT: "to extract",
    PlanAction.SKIP_DONE: "already extracted",
    PlanAction.SKIP_TARGET_EXISTS: "folder with the same name exists",
    PlanAction.CHANGED: "changed since extracted",
}
_PLAN_FOOTER = (
    "Each archive is extracted into a new folder next to it. "
    "Nothing is overwritten and the archives are not changed."
)
_NOTHING = "Nothing to extract."
_CANCELLED = "Cancelled."
_INDEX_HINT = "Run `docsearch index` to make the extracted documents searchable."
_BYTES_PER_MB = 1024 * 1024


def register(app: typer.Typer) -> None:
    """Add the ``extract-archives`` command to the root app."""
    app.command("extract-archives")(extract_archives)


def extract_archives(
    ctx: typer.Context,
    roots: Annotated[
        list[Path] | None,
        typer.Argument(
            metavar="ROOTS",
            help="Folders to search for archives. Default: the roots in the config.",
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Show the plan and the target folders. Writes nothing."),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", help="Extract without asking for confirmation."),
    ] = False,
) -> None:
    """Extract ZIP, 7z and RAR archives into new folders next to them. Originals are kept."""
    cli = get_context(ctx)
    if cli.as_json and not yes and not dry_run:
        print_error(_JSON_NEEDS_YES)
        raise typer.Exit(code=ExitCode.USAGE)
    container = load_container(ctx)
    chosen = tuple(roots) if roots else container.settings.roots
    if not chosen:
        print_error(_NO_ROOTS)
        raise typer.Exit(code=ExitCode.USAGE)
    plan = call_or_exit(lambda: container.archives.plan(chosen))
    if not cli.as_json:
        _print_plan(plan)
    if dry_run:
        _finish_dry_run(cli, plan)
    if plan.to_extract == 0:
        _finish_nothing(cli, plan)
    if not yes and not _confirmed(plan):
        typer.echo(_CANCELLED)
        raise typer.Exit(code=ExitCode.OK)
    progress = _progress_printer() if _show_progress(cli) else None
    summary = call_or_exit(lambda: container.archives.extract(plan, progress=progress))
    if progress is not None:
        typer.echo("", err=True)
    if cli.as_json:
        print_json({"plan": plan_to_dict(plan), "summary": summary_to_dict(summary)})
    else:
        _print_summary(summary)
    if _failed_total(summary.failed) > 0:
        raise typer.Exit(code=ExitCode.FAILURE)


def _finish_dry_run(cli: CliContext, plan: ArchivePlan) -> NoReturn:
    """Dry run: show the targets and stop. Always exits 0."""
    if cli.as_json:
        print_json({"plan": plan_to_dict(plan)})
    else:
        for item in plan.items:
            if item.action is PlanAction.EXTRACT:
                typer.echo(f"{item.path.as_posix()} → {item.target.as_posix()}")
    raise typer.Exit(code=ExitCode.OK)


def _finish_nothing(cli: CliContext, plan: ArchivePlan) -> NoReturn:
    """Nothing to extract: report it and stop. Always exits 0."""
    if cli.as_json:
        print_json({"plan": plan_to_dict(plan)})
    else:
        typer.echo(_NOTHING)
    raise typer.Exit(code=ExitCode.OK)


def _confirmed(plan: ArchivePlan) -> bool:
    return typer.confirm(f"Extract {plan.to_extract} archives?", default=False)


def _show_progress(cli: CliContext) -> bool:
    """Progress goes to stderr only in a terminal, never with ``--json``."""
    stream = sys.stderr
    return not cli.as_json and stream is not None and stream.isatty()


def _progress_printer() -> Callable[[ArchiveProgress], None]:
    """Rewrite one status line on stderr: ``[n/total] <archive path>``."""

    def show(event: ArchiveProgress) -> None:
        typer.echo(
            f"\r[{event.done + 1}/{event.total}] {event.path.as_posix()}", err=True, nl=False
        )

    return show


def _print_plan(plan: ArchivePlan) -> None:
    counts = plan.counts_by_action()
    rows = [(_ACTION_LABELS[action], counts[action]) for action in PlanAction]
    print_table(["Action", "Archives"], rows)
    typer.echo(f"Total size to extract: {_megabytes(plan.total_bytes)} MB")
    if plan.unreadable > 0:
        typer.echo(f"Could not be read (skipped): {plan.unreadable}")
    typer.echo(_PLAN_FOOTER)


def _print_summary(summary: ArchiveRunSummary) -> None:
    rows: list[tuple[str, object]] = [
        ("Extracted", summary.extracted),
        ("Files written", summary.files_written),
        ("Size written (MB)", _megabytes(summary.bytes_written)),
        ("Skipped: already extracted", summary.skipped_done),
        ("Skipped: folder exists", summary.skipped_target_exists),
        ("Skipped: changed since extracted", summary.changed),
        ("Nested archives extracted", summary.nested),
        ("Too deep (not extracted)", summary.too_deep),
        ("Failed", _failed_total(summary.failed)),
    ]
    rows.extend((f"  {reason.value}", count) for reason, count in _failed_rows(summary.failed))
    print_table(["Result", "Count"], rows)
    typer.echo(_INDEX_HINT)


def plan_to_dict(plan: ArchivePlan) -> dict[str, object]:
    """The plan as counts only: no paths."""
    counts = plan.counts_by_action()
    return {
        "to_extract": plan.to_extract,
        "total_bytes": plan.total_bytes,
        "unreadable": plan.unreadable,
        "counts": {action.value: counts[action] for action in PlanAction},
    }


def summary_to_dict(summary: ArchiveRunSummary) -> dict[str, object]:
    """The run summary as counts and reason codes only."""
    return {
        "extracted": summary.extracted,
        "skipped_done": summary.skipped_done,
        "skipped_target_exists": summary.skipped_target_exists,
        "changed": summary.changed,
        "files_written": summary.files_written,
        "bytes_written": summary.bytes_written,
        "nested": summary.nested,
        "too_deep": summary.too_deep,
        "cancelled": summary.cancelled,
        "failed": {reason.value: count for reason, count in _failed_rows(summary.failed)},
    }


def _failed_rows(failed: Mapping[FailureReason, int]) -> list[tuple[FailureReason, int]]:
    """One row per reason code that has a count above zero, in enum order."""
    return [(reason, failed[reason]) for reason in FailureReason if failed.get(reason, 0) > 0]


def _failed_total(failed: Mapping[FailureReason, int]) -> int:
    return sum(count for _, count in _failed_rows(failed))


def _megabytes(size: int) -> str:
    return f"{size / _BYTES_PER_MB:.1f}"
