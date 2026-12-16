"""Where the app icon pictures live and which one each size uses (D-096). No Qt here.

Two pictures of the same design ship with the package under ``gui/resources/icons``: a detailed
one for 48 px and up, and a simplified one with thicker shapes for 32 px and below, so the small
sizes stay readable. ``gui/icons.py`` scales them for the window and the tray;
``scripts/make_app_icon.py`` turns them into the programs' ``.ico``.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.common.paths import resource_dir

APP_ICON_SIZES: tuple[int, ...] = (16, 20, 24, 32, 40, 48, 64, 128, 256)
ICON_FOLDER: tuple[str, ...] = ("gui", "resources", "icons")
LARGE_ICON = "app-icon.png"
SMALL_ICON = "app-icon-small.png"
SMALL_MAX_SIZE = 32  # this size and below use the simplified picture


def icon_folder() -> Path:
    """The folder with the icon pictures, from the source tree or a packaged build."""
    return resource_dir().joinpath(*ICON_FOLDER)


def icon_source(size: int) -> Path:
    """The picture to scale for an icon of ``size`` pixels."""
    name = SMALL_ICON if size <= SMALL_MAX_SIZE else LARGE_ICON
    return icon_folder() / name
