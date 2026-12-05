"""Application data locations.

All paths live under one directory: ``$DOCSEARCH_DATA_DIR`` when set (used by tests and
portable installs), otherwise ``%LOCALAPPDATA%\\DocSearch``. Directories are created on
first use; files (config, database) are created by their owners.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_DATA_DIR = "DOCSEARCH_DATA_DIR"
APP_DIR_NAME = "DocSearch"
CONFIG_FILE_NAME = "config.toml"
DB_FILE_NAME = "index.db"
LOGS_DIR_NAME = "logs"
CACHE_DIR_NAME = "cache"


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
