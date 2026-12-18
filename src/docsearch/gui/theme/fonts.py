"""Bundled fonts of the desktop app (M14-T01, D-103): Be Vietnam Pro and Inter, OFL-1.1.

The six static TTF files sit in ``gui/resources/fonts`` (see ``SHA256SUMS`` there).
:func:`load_fonts` registers each file with Qt and reports which family name to use. A file that
is missing or that Qt rejects is recorded, and its family falls back to Segoe UI, so a broken font
never stops the app. Nothing is applied to the widgets here; the theme decides which family to use.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QFontDatabase

from docsearch.common.paths import resource_dir

log = logging.getLogger(__name__)

FONT_FOLDER: tuple[str, ...] = ("gui", "resources", "fonts")
UI_FAMILY = "Be Vietnam Pro"
UI_FILES: tuple[str, ...] = (
    "BeVietnamPro-Regular.ttf",
    "BeVietnamPro-Medium.ttf",
    "BeVietnamPro-SemiBold.ttf",
)
NUMBERS_FAMILY = "Inter"
NUMBERS_FILES: tuple[str, ...] = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
FONT_FILES: tuple[str, ...] = UI_FILES + NUMBERS_FILES
FALLBACK_FAMILY = "Segoe UI"


@dataclass(frozen=True)
class FontFamilies:
    """The family names the theme may use, and which font files loaded."""

    ui: str  # "Be Vietnam Pro" if its three files loaded, else FALLBACK_FAMILY
    numbers: str  # "Inter" if its three files loaded, else FALLBACK_FAMILY
    loaded: tuple[str, ...]  # file names registered
    missing: tuple[str, ...]  # file names absent, unreadable or rejected by Qt


def font_folder() -> Path:
    """The folder with the font files, from the source tree or a packaged build."""
    return resource_dir().joinpath(*FONT_FOLDER)


def load_fonts(database: QFontDatabase, folder: Path | None = None) -> FontFamilies:
    """Register the bundled font files and return the family names to use.

    Never raises. Writes one log line: a warning naming the missing files, or a debug line when
    all files loaded. The family name Qt reports for a file is used when it is not empty.
    """
    base = font_folder() if folder is None else folder
    reported: dict[str, str] = {}
    missing: list[str] = []
    for name in FONT_FILES:
        family = _register(database, base / name)
        if family is None:
            missing.append(name)
        else:
            reported[name] = family
    loaded = tuple(name for name in FONT_FILES if name in reported)
    result = FontFamilies(
        ui=_family(UI_FILES, UI_FAMILY, reported),
        numbers=_family(NUMBERS_FILES, NUMBERS_FAMILY, reported),
        loaded=loaded,
        missing=tuple(missing),
    )
    _log_result(result)
    return result


def _register(database: QFontDatabase, path: Path) -> str | None:
    """Register one file. Returns the family Qt reports ("" when none), or None if unusable."""
    if not path.is_file():
        return None
    font_id = database.addApplicationFont(str(path))
    if font_id < 0:
        return None
    names = database.applicationFontFamilies(font_id)
    return names[0] if names else ""


def _family(files: tuple[str, ...], default: str, reported: dict[str, str]) -> str:
    """The family to use: only when all its files loaded; the reported name if Qt gave one."""
    if not all(name in reported for name in files):
        return FALLBACK_FAMILY
    return reported[files[0]] or default


def _log_result(result: FontFamilies) -> None:
    if result.missing:
        log.warning(
            "bundled fonts missing or rejected, using %s: %s",
            FALLBACK_FAMILY,
            ", ".join(result.missing),
        )
    else:
        log.debug("bundled fonts loaded: %s", ", ".join(result.loaded))
