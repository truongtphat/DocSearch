"""Limits, restart and nightly field sets and catalog keys of the settings (M5-T08). No Qt."""

from __future__ import annotations

import os

DPI_RANGE: tuple[int, int] = (150, 400)
WORKERS_MIN = 1
# The config layer accepts up to 32 workers; this window never offers more than the machine has.
CONFIG_WORKERS_MAX = 32
WORKERS_MAX = max(WORKERS_MIN, min(os.cpu_count() or WORKERS_MIN, CONFIG_WORKERS_MAX))
# Settings the indexer process reads when it starts. Changing one restarts the indexer.
RESTART_FIELDS: frozenset[str] = frozenset(
    {"roots", "excluded_folders", "ocr_mode", "ocr_dpi", "workers"}
)
ERROR_DPI = "settings.error.dpi"
ERROR_WORKERS = "settings.error.workers"
ERROR_SAVE = "settings.error.save"
ERROR_NIGHTLY_TIME = "settings.error.nightly_time"
ERROR_AUTO_PAUSE_CPU = "settings.error.auto_pause_cpu"
AUTO_PAUSE_CPU_MIN = 10
AUTO_PAUSE_CPU_MAX = 100
ERROR_SCHEDULE = "settings.error.schedule"
ERROR_HOTKEY = "settings.hotkey_invalid"
# Settings that decide whether and when the nightly task runs (M6-T03).
NIGHTLY_FIELDS: frozenset[str] = frozenset({"nightly_enabled", "nightly_time"})

__all__ = [
    "AUTO_PAUSE_CPU_MAX",
    "AUTO_PAUSE_CPU_MIN",
    "CONFIG_WORKERS_MAX",
    "DPI_RANGE",
    "ERROR_AUTO_PAUSE_CPU",
    "ERROR_DPI",
    "ERROR_HOTKEY",
    "ERROR_NIGHTLY_TIME",
    "ERROR_SAVE",
    "ERROR_SCHEDULE",
    "ERROR_WORKERS",
    "NIGHTLY_FIELDS",
    "RESTART_FIELDS",
    "WORKERS_MAX",
    "WORKERS_MIN",
]
