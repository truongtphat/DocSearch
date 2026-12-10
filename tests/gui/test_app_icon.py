"""The app icon drawn in code (M10-T09): every size, the corners, the colours, the .ico writer.

The drawing needs a ``QGuiApplication``, so the tests use ``qtbot``. The icon script is loaded from
its file with importlib, as the build tests load their scripts.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot

from docsearch.gui.icons import APP_ICON_SIZES, app_icon, app_icon_image
from docsearch.gui.theme import TOKENS, qcolor

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "make_app_icon.py"
APP_SOURCE = REPO / "src" / "docsearch" / "gui" / "app.py"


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
    assert background == _rgb(TOKENS.icon_background)
    page = _pixel_rgb(image, int(0.30 * size), int(0.25 * size))
    assert page == _rgb(TOKENS.icon_page)


@pytest.mark.gui
def test_app_icon_has_every_size(qtbot: QtBot) -> None:
    available = app_icon().availableSizes()

    for size in APP_ICON_SIZES:
        assert QSize(size, size) in available


@pytest.mark.gui
def test_lens_drawn_at_16px(qtbot: QtBot) -> None:
    size = 16
    image = app_icon_image(size)
    ring_x = int(0.60 * size + 0.16 * size)
    ring_y = int(0.60 * size)
    lens = _rgb(TOKENS.icon_lens)
    others = (_rgb(TOKENS.icon_page), _rgb(TOKENS.icon_background))

    nearer_lens = [
        (x, y)
        for x in range(ring_x - 1, ring_x + 2)
        for y in range(ring_y - 1, ring_y + 2)
        if _distance(_pixel_rgb(image, x, y), lens)
        < min(_distance(_pixel_rgb(image, x, y), other) for other in others)
    ]

    assert nearer_lens, "the magnifier ring does not show at 16 px"


@pytest.mark.gui
def test_make_app_icon_writes_all_sizes(qtbot: QtBot, tmp_path: Path) -> None:
    script = _load_script("make_app_icon_under_test")
    out = tmp_path / "x.ico"

    count = script.write_icon(out)

    assert count == len(APP_ICON_SIZES)
    with Image.open(out) as written:
        assert written.format == "ICO"
        assert set(written.info["sizes"]) == {(size, size) for size in APP_ICON_SIZES}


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
