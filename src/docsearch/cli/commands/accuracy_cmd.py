"""``docsearch accuracy-report``: run a golden list on the live index, write the reports (M6-T06).

The reports go to ``accuracy.json`` and ``accuracy.md``. Exit codes: 0 every target met, 1 a
target missed, 2 golden file unreadable or invalid, 3 configuration or index error. The console
summary prints verdicts, counts and query ids only: no snippets and no document text.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from docsearch.accuracy.runner import Targets
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import ExitCode, exit_code_for, print_error, print_json
from docsearch.common.errors import DocSearchError
from docsearch.common.paths import app_data_dir
from docsearch.services.accuracy import (
    AccuracyIndexError,
    AccuracyOutcome,
    AccuracyService,
    GoldenInputError,
)

REPORT_FOLDER = "reports"
REAL_REPORT_FOLDER = Path(REPORT_FOLDER) / "real"


def register(app: typer.Typer) -> None:
    """Add the ``accuracy-report`` command to the root app."""
    app.command("accuracy-report")(accuracy_report)


def accuracy_report(
    ctx: typer.Context,
    golden: Annotated[
        Path,
        typer.Argument(help="Golden list (TOML). Its folder is the root of the file paths."),
    ],
    *,
    out: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="Folder for accuracy.json and accuracy.md. Default: reports/real if it exists "
            "here, else the reports folder in the app data folder.",
        ),
    ] = None,
    as_json: Annotated[
        bool, typer.Option("--json", help="Print the result as JSON on stdout.")
    ] = False,
) -> None:
    """Run a golden list on the index and write JSON and Markdown accuracy reports."""
    cli = get_context(ctx)
    container = load_container(ctx)
    service = AccuracyService(container.search)
    try:
        outcome = service.run(golden, out or default_out_dir(), Targets())
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=_exit_code(exc)) from exc
    if as_json or cli.as_json:
        print_json(outcome_to_dict(outcome))
    else:
        _print_summary(outcome)
    if not outcome.passed:
        raise typer.Exit(code=ExitCode.FAILURE)


def default_out_dir() -> Path:
    """``reports/real`` under the current folder when it exists (the owner's folder), otherwise
    the reports folder in the app data folder."""
    real = Path.cwd() / REAL_REPORT_FOLDER
    if real.is_dir():
        return real
    return app_data_dir() / REPORT_FOLDER


def _exit_code(exc: DocSearchError) -> ExitCode:
    if isinstance(exc, GoldenInputError):
        return ExitCode.USAGE
    if isinstance(exc, AccuracyIndexError):
        return ExitCode.CONFIG
    return exit_code_for(exc)


def outcome_to_dict(outcome: AccuracyOutcome) -> dict[str, Any]:
    """The outcome as JSON-ready data: verdicts, aggregate numbers, query ids and report paths."""
    overall = outcome.run.overall
    return {
        "passed": outcome.passed,
        "verdicts": [
            {"name": v.name, "value": v.value, "target": v.target, "passed": v.passed}
            for v in outcome.verdicts
        ],
        "queries": overall.count,
        "recall": overall.recall,
        "precision": overall.precision,
        "page_accuracy": overall.page_accuracy,
        "must_not_violations": overall.must_not_violations,
        "failed_ids": list(overall.failed_ids),
        "json_path": str(outcome.json_path),
        "md_path": str(outcome.md_path),
    }


def _print_summary(outcome: AccuracyOutcome) -> None:
    overall = outcome.run.overall
    passed_count = sum(1 for verdict in outcome.verdicts if verdict.passed)
    typer.echo(f"Accuracy: {passed_count} of {len(outcome.verdicts)} targets met")
    for verdict in outcome.verdicts:
        mark = "PASS" if verdict.passed else "FAIL"
        typer.echo(f"  {mark} {verdict.name}: {verdict.value:g} (target {verdict.target})")
    typer.echo(f"Queries: {overall.count}, failed: {len(overall.failed_ids)}")
    if overall.failed_ids:
        typer.echo("Failed query ids: " + ", ".join(overall.failed_ids))
    typer.echo(f"JSON report: {outcome.json_path}")
    typer.echo(f"Markdown report: {outcome.md_path}")
