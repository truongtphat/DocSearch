"""The app icon (M10-T09, D-096): pictures, every size, corners, colour, the .ico writer.

Scaling needs a ``QGuiApplication``, so the Qt tests use ``qtbot``. The icon script is loaded from
its file with importlib, as the build tests load their scripts.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image, ImageChops
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot

from docsearch.gui.icon_files import (
    APP_ICON_SIZES,
    LARGE_ICON,
    SMALL_ICON,
    SMALL_MAX_SIZE,
    icon_folder,
    icon_source,
)
from docsearch.gui.icons import app_icon, app_icon_image
from docsearch.gui.theme import TOKENS, qcolor

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "make_app_icon.py"
APP_SOURCE = REPO / "src" / "docsearch" / "gui" / "app.py"
INSTALLER_PICTURE = REPO / "build" / "assets" / "installer-icon.png"
MAX_PICTURE_BYTES = 1_000_000  # the repo's large-file rule
BLUE_TOLERANCE = 60  # the design is a soft gradient around the theme blue


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    red, green, blue = qcolor(hex_colour).getRgb()[:3]
    return (red, green, blue)


def _pixel_rgb(image: QImage, x: int, y: int) -> tuple[int, int, int]:
    red, green, blue = image.pixelColor(x, y).getRgb()[:3]
    return (red, green, blue)


def _distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return sum((left - right) ** 2 for left, right in zip(a, b, strict=True)) ** 0.5


def _load_script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up while it executes
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "path", [icon_folder() / LARGE_ICON, icon_folder() / SMALL_ICON, INSTALLER_PICTURE]
)
def test_pictures_are_square_transparent_and_small(path: Path) -> None:
    assert path.stat().st_size < MAX_PICTURE_BYTES
    with Image.open(path) as picture:
        rgba = picture.convert("RGBA")
    assert rgba.width == rgba.height >= 256
    last = rgba.width - 1
    for corner in ((0, 0), (last, 0), (0, last), (last, last)):
        assert rgba.getpixel(corner)[3] == 0, corner


@pytest.mark.parametrize(
    ("size", "name"),
    [(16, SMALL_ICON), (SMALL_MAX_SIZE, SMALL_ICON), (40, LARGE_ICON), (256, LARGE_ICON)],
)
def test_small_sizes_use_the_simplified_picture(size: int, name: str) -> None:
    assert icon_source(size).name == name


@pytest.mark.gui
@pytest.mark.parametrize("size", APP_ICON_SIZES)
def test_app_icon_image_every_size(qtbot: QtBot, size: int) -> None:
    image = app_icon_image(size)

    assert image.width() == size
    assert image.height() == size
    assert not image.isNull()
    for x, y in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
        assert image.pixelColor(x, y).alpha() == 0, (x, y)
    background = _pixel_rgb(image, int(0.10 * size), int(0.50 * size))
    assert _distance(background, _rgb(TOKENS.primary)) < BLUE_TOLERANCE


@pytest.mark.gui
def test_app_icon_has_every_size(qtbot: QtBot) -> None:
    available = app_icon().availableSizes()

    for size in APP_ICON_SIZES:
        assert QSize(size, size) in available


@pytest.mark.gui
@pytest.mark.parametrize("kind", ["app", "installer"])
def test_make_app_icon_writes_all_sizes(qtbot: QtBot, tmp_path: Path, kind: str) -> None:
    script = _load_script(f"make_app_icon_{kind}_under_test")
    out = tmp_path / "x.ico"

    count = script.write_icon(out, kind)

    assert count == len(APP_ICON_SIZES)
    with Image.open(out) as written:
        assert written.format == "ICO"
        assert set(written.info["sizes"]) == {(size, size) for size in APP_ICON_SIZES}


def test_app_ico_takes_16px_from_the_simplified_picture(tmp_path: Path) -> None:
    script = _load_script("make_app_icon_small_under_test")
    out = tmp_path / "x.ico"
    script.write_icon(out, "app")
    expected = {
        name: Image.open(icon_folder() / name)
        .convert("RGBA")
        .resize((16, 16), Image.Resampling.LANCZOS)
        for name in (SMALL_ICON, LARGE_ICON)
    }

    with Image.open(out) as written:
        written.size = (16, 16)
        written.load()
        frame = written.convert("RGBA")

    assert ImageChops.difference(frame, expected[SMALL_ICON]).getbbox() is None
    assert ImageChops.difference(frame, expected[LARGE_ICON]).getbbox() is not None


@pytest.mark.gui
def test_make_app_icon_cli_bad_folder(qtbot: QtBot, tmp_path: Path) -> None:
    script = _load_script("make_app_icon_cli_under_test")
    blocker = tmp_path / "not-a-folder.txt"
    blocker.write_text("a file, not a folder", encoding="utf-8")

    code = script.main(["--out", str(blocker / "x.ico")])

    assert code == 1


def test_app_sets_the_window_icon_after_the_theme() -> None:
    text = APP_SOURCE.read_text(encoding="utf-8")

    assert text.count("app.setWindowIcon(app_icon())") == 2
    assert text.index("apply_theme(app)") < text.index("app.setWindowIcon(app_icon())")
