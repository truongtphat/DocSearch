"""Start-up lines for the log file, so a problem on another PC can be read from its log (M10-T07).

Only paths, settings and versions are logged: never document text, never search words.
"""

from __future__ import annotations

import logging
import platform
import sys
from datetime import date
from pathlib import Path

from docsearch import __version__
from docsearch.common.fs import to_os_path
from docsearch.common.logging import prune_logs
from docsearch.common.paths import app_data_dir, is_frozen, logs_dir
from docsearch.config.settings import Settings

log = logging.getLogger("docsearch.start")

_FILE_ATTRIBUTE_HIDDEN = 0x2
_FILE_ATTRIBUTE_SYSTEM = 0x4


def describe_root(root: Path) -> str:
    """One word list about a source folder: missing, not a folder, hidden, system, or ok."""
    os_path = Path(to_os_path(root))
    try:
        st = os_path.stat()
    except OSError as exc:
        return f"missing ({type(exc).__name__})"
    if not os_path.is_dir():
        return "not a folder"
    attributes: int = getattr(st, "st_file_attributes", 0)
    marks = [
        name
        for name, bit in (("hidden", _FILE_ATTRIBUTE_HIDDEN), ("system", _FILE_ATTRIBUTE_SYSTEM))
        if attributes & bit
    ]
    return "ok" if not marks else "ok, marked " + "+".join(marks)


def log_start(program: str, settings: Settings, config_file: Path | None) -> None:
    """Log the program, versions, data folder, config file and every source folder."""
    log.info(
        "%s started: DocSearch %s, Python %s, %s, packaged=%s",
        program,
        __version__,
        platform.python_version(),
        platform.platform(),
        is_frozen(),
    )
    log.info("program file: %s", sys.executable)
    log.info("data folder: %s", settings.data_dir or app_data_dir())
    log.info("config file: %s", config_file if config_file is not None else "default")
    log.info(
        "file types: %s; excluded folders: %s; excluded patterns: %s",
        ", ".join(settings.include_globs),
        ", ".join(settings.excluded_folders) or "none",
        ", ".join(settings.exclude_globs) or "none",
    )
    if not settings.roots:
        log.warning("no source folder is set")
    for root in settings.roots:
        log.info("source folder: %s (%s)", root, describe_root(root))
    deleted = prune_logs(logs_dir(), settings.log_keep_days, date.today())
    log.info("log files kept for %d days; %d old file(s) deleted", settings.log_keep_days, deleted)
