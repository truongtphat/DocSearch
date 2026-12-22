"""``docsearch config init``, ``show`` and ``remove-folder`` (the last in its own module)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import typer

from docsearch.cli.commands.config_remove_cmd import add_remove_folder
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import ExitCode, print_error, print_json, print_status, print_table
from docsearch.common.errors import ConfigError
from docsearch.common.paths import config_path
from docsearch.config.loader import default_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import OcrMode

_NOT_SET = "(not set)"


def register(app: typer.Typer) -> None:
    """Add the ``config`` sub-command group to the root app."""
    config_app = typer.Typer(
        name="config",
        help="Create and inspect the configuration file.",
        no_args_is_help=True,
        add_completion=False,
    )
    config_app.command("init")(init_config)
    config_app.command("show")(show_config)
    add_remove_folder(config_app)
    app.add_typer(config_app, name="config")


def init_config(
    ctx: typer.Context,
    force: Annotated[
        bool, typer.Option("--force", help="Overwrite the file if it already exists.")
    ] = False,
) -> None:
    """Write the default settings to the configuration file."""
    cli = get_context(ctx)
    target = cli.config_path if cli.config_path is not None else config_path()
    if target.exists() and not force:
        print_error(f"config file already exists: {target} (use --force to overwrite)")
        raise typer.Exit(code=ExitCode.USAGE)
    try:
        write_settings(default_settings(), target)
    except ConfigError as exc:
        print_error(str(exc))
        raise typer.Exit(code=ExitCode.CONFIG) from exc
    if cli.as_json:
        print_json({"config_path": target.as_posix(), "written": True})
    else:
        print_status(f"wrote default settings to {target}")


def show_config(ctx: typer.Context) -> None:
    """Print the effective settings: the file merged over the defaults."""
    cli = get_context(ctx)
    container = load_container(ctx)
    data = settings_as_data(container.settings)
    if cli.as_json:
        print_json(data)
    else:
        print_table(["key", "value"], _table_rows(data))


def settings_as_data(settings: Settings) -> dict[str, object]:
    """Return the settings as plain JSON-ready values; paths use ``/`` separators."""
    classify = settings.classify
    return {
        "roots": [root.as_posix() for root in settings.roots],
        "include_globs": list(settings.include_globs),
        "exclude_globs": list(settings.exclude_globs),
        "excluded_folders": list(settings.excluded_folders),
        "workers": settings.workers,
        "ocr_mode": str(OcrMode(settings.ocr_mode)),
        "ocr_dpi": settings.ocr_dpi,
        "tessdata_model": settings.tessdata_model,
        "languages": list(settings.languages),
        "ui_language": settings.ui_language,
        "data_dir": _optional_path(settings.data_dir),
        "classify": {
            "min_text_chars": classify.min_text_chars,
            "mixed_image_coverage": classify.mixed_image_coverage,
        },
    }


def _optional_path(path: Path | None) -> str | None:
    return None if path is None else path.as_posix()


def _display(value: object) -> object:
    if value is None:
        return _NOT_SET
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return value


def _table_rows(data: Mapping[str, object]) -> list[tuple[str, object]]:
    """Flatten one level of nesting: ``classify`` becomes ``classify.<key>`` rows."""
    rows: list[tuple[str, object]] = []
    for key, value in data.items():
        if isinstance(value, Mapping):
            rows.extend((f"{key}.{sub}", _display(sub_value)) for sub, sub_value in value.items())
        else:
            rows.append((key, _display(value)))
    return rows
