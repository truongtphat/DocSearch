"""``docsearch survey``: describe the document set and optionally write a report file.

The command parses arguments, shows progress and prints. All numbers come from the survey
service and ``services/survey_report.py``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

import typer

from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    exit_code_for,
    print_error,
    print_json,
    print_status,
    print_table,
)
from docsearch.common.errors import DocSearchError
from docsearch.services.survey import SurveyProgress, SurveyReport, SurveyService
from docsearch.services.survey_report import (
    problem_line,
    render_markdown,
    report_to_dict,
    summary_rows,
)

ReportFormat = Literal["md", "json"]
_EXTENSION_FORMATS: dict[str, ReportFormat] = {".md": "md", ".json": "json"}
_NO_ROOTS = "no roots: pass folders or set roots in the config"


def register(app: typer.Typer) -> None:
    """Add the ``survey`` command to the root app."""
    app.command("survey")(survey)


def survey(
    ctx: typer.Context,
    roots: Annotated[
        list[Path] | None,
        typer.Argument(help="Folders to survey. Default: the roots set in the config."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Write the report to FILE: a .md or .json file."),
    ] = None,
    aggregate_only: Annotated[
        bool,
        typer.Option(
            "--aggregate-only",
            help="Leave every file path out of the report (numbers only).",
        ),
    ] = False,
) -> None:
    """Count files, pages and problems under the source folders. Reads no text into output."""
    cli = get_context(ctx)
    report_format = _report_format(out)
    container = load_container(ctx)
    chosen = _choose_roots(roots, container.settings.roots)
    if not chosen:
        print_error(_NO_ROOTS)
        raise typer.Exit(code=ExitCode.USAGE)
    show_progress = not cli.as_json and _stderr_is_tty()
    report = _run_survey(container.survey, chosen, show_progress)
    include_paths = not aggregate_only
    _warn_offline(report, aggregate_only)
    if cli.as_json:
        print_json(report_to_dict(report, include_paths=include_paths))
    else:
        _print_summary(report)
    if out is not None and report_format is not None:
        _write_report(out, report, report_format, include_paths)
    if _all_offline(report, chosen):
        raise typer.Exit(code=ExitCode.OFFLINE)


def _report_format(out: Path | None) -> ReportFormat | None:
    """The format chosen by the ``--out`` extension; a usage error for any other extension."""
    if out is None:
        return None
    report_format = _EXTENSION_FORMATS.get(out.suffix.lower())
    if report_format is None:
        print_error(f"--out must end in .md or .json: {out.name}")
        raise typer.Exit(code=ExitCode.USAGE)
    return report_format


def _choose_roots(given: Sequence[Path] | None, configured: Sequence[Path]) -> tuple[Path, ...]:
    return tuple(given) if given else tuple(configured)


def _stderr_is_tty() -> bool:
    stream = sys.stderr
    return stream is not None and stream.isatty()


def _progress_printer() -> Callable[[SurveyProgress], None]:
    """Rewrite one status line on stderr with the running file count."""

    def show(event: SurveyProgress) -> None:
        typer.echo(f"\rfiles seen: {event.files_seen:,}", err=True, nl=False)

    return show


def _run_survey(service: SurveyService, roots: Sequence[Path], show_progress: bool) -> SurveyReport:
    progress = _progress_printer() if show_progress else None
    try:
        report = service.run(roots, progress=progress)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc
    if show_progress:
        typer.echo("", err=True)
    return report


def _warn_offline(report: SurveyReport, aggregate_only: bool) -> None:
    for root in report.offline_roots:
        label = "(path hidden)" if aggregate_only else root.as_posix()
        print_status(f"warning: source folder offline, skipped: {label}")


def _all_offline(report: SurveyReport, roots: Sequence[Path]) -> bool:
    return len(roots) > 0 and len(report.offline_roots) == len(roots)


def _print_summary(report: SurveyReport) -> None:
    print_table(["Measure", "Value"], summary_rows(report))
    typer.echo(problem_line(report))


def _write_report(
    target: Path, report: SurveyReport, report_format: ReportFormat, include_paths: bool
) -> None:
    if report_format == "md":
        text = render_markdown(report, include_paths=include_paths, generated=datetime.now().date())
    else:
        text = json.dumps(
            report_to_dict(report, include_paths=include_paths), ensure_ascii=False, indent=2
        )
        text += "\n"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    except OSError as exc:
        print_error(f"cannot write report file: {target.name} ({exc.strerror})")
        raise typer.Exit(code=ExitCode.FAILURE) from exc
    print_status(f"wrote report: {target.as_posix()}")
