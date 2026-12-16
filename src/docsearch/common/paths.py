"""Application data locations.

All paths live under one directory: ``$DOCSEARCH_DATA_DIR`` when set (used by tests and
portable installs), otherwise ``%LOCALAPPDATA%\\DocSearch``. Directories are created on
first use; files (config, database) are created by their owners.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ENV_DATA_DIR = "DOCSEARCH_DATA_DIR"
APP_DIR_NAME = "DocSearch"
CONFIG_FILE_NAME = "config.toml"
DB_FILE_NAME = "index.db"
LOGS_DIR_NAME = "logs"
CACHE_DIR_NAME = "cache"
PACKAGE_NAME = "docsearch"
CLI_PROGRAM_NAME = "docsearch-cli.exe"


def is_frozen() -> bool:
    """True when running from a PyInstaller build (the packaged app, M6-T09)."""
    return bool(getattr(sys, "frozen", False))


def cli_command() -> str:
    """The name the user types for the command line: ``docsearch-cli`` when installed (D-074),
    ``docsearch`` in a developer setup. Texts that tell the user what to run use this."""
    return "docsearch-cli" if is_frozen() else PACKAGE_NAME


def resource_dir() -> Path:
    """Root of the packaged resources: ``gui/i18n``, ``tessdata``, ``tesseract`` (M6-T09).

    From the source tree this is the ``docsearch`` package folder. In a PyInstaller build the
    bundle is unpacked at ``sys._MEIPASS`` and the build puts the package resources under its
    ``docsearch`` folder, so the same relative paths work in both modes.
    """
    if is_frozen():
        bundle = getattr(sys, "_MEIPASS", None)
        base = Path(bundle) if bundle else Path(sys.executable).parent
        return base / PACKAGE_NAME
    return Path(__file__).resolve().parents[1]


def cli_program() -> Path:
    """The console program of a packaged build: ``docsearch-cli.exe`` next to the running program.

    In a packaged build ``sys.executable`` is the GUI program, so the indexer and the nightly
    task must start the CLI program by this path (M6-T09).
    """
    return Path(sys.executable).parent / CLI_PROGRAM_NAME


def _base_dir() -> Path:
    """Return the directory that holds the app data directory (not created)."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local)
    # Non-Windows fallback (tests and development on other systems).
    return Path.home() / ".local" / "share"


def app_data_dir() -> Path:
    """Return the app data directory, creating it if needed."""
    override = os.environ.get(ENV_DATA_DIR)
    path = Path(override) if override else _base_dir() / APP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    """Return the path of ``config.toml`` (the file itself is not created)."""
    return app_data_dir() / CONFIG_FILE_NAME


def db_path() -> Path:
    """Return the path of the index database (the file itself is not created)."""
    return app_data_dir() / DB_FILE_NAME


def _subdir(name: str) -> Path:
    path = app_data_dir() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def logs_dir() -> Path:
    """Return the log directory, creating it if needed."""
    return _subdir(LOGS_DIR_NAME)


def cache_dir() -> Path:
    """Return the cache directory, creating it if needed."""
    return _subdir(CACHE_DIR_NAME)


DOCS_DIR_NAME = "docs"


def docs_dir() -> Path:
    """Folder of the user guide and its pictures (M8-T15).

    In a packaged build the guide sits in the bundle folder (``sys._MEIPASS``, next to the
    program files); from the source tree it is the repository's ``docs`` folder.
    """
    if is_frozen():
        bundle = getattr(sys, "_MEIPASS", None)
        base = Path(bundle) if bundle else Path(sys.executable).parent
        return base / DOCS_DIR_NAME
    return Path(__file__).resolve().parents[3] / DOCS_DIR_NAME
