"""Write the app icon as a multi-size Windows .ico file (M10-T09).

The picture is drawn by docsearch.gui.icons, one drawing per size (no down-scaling of one image),
so the small sizes stay sharp. The file is a build input: scripts/build.ps1 and scripts/installer.ps1
write it to build/icon/DocSearch.ico, which git ignores.

Run from the repository root with the project venv:
    .venv\\Scripts\\python scripts/make_app_icon.py [--out build/icon/DocSearch.ico]

Exit 0 when the file is written; exit 1 with a message on stderr otherwise.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

# Drawing needs no display; set before any Qt object is created (the platform is read then).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402 - imports follow the platform setting above
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from docsearch.gui.icons import APP_ICON_SIZES, app_icon_image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "build" / "icon" / "DocSearch.ico"


def _application() -> QGuiApplication:
    existing = QGuiApplication.instance()
    if isinstance(existing, QGuiApplication):
        return existing
    return QGuiApplication([])


def _to_pillow(image: QImage) -> Image.Image:
    """The picture as an RGBA Pillow image, passed through PNG bytes in memory."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    try:
        if not image.save(buffer, "PNG"):
            raise RuntimeError("the icon picture could not be encoded")
    finally:
        buffer.close()
    with Image.open(io.BytesIO(bytes(data))) as opened:
        return opened.convert("RGBA")


def write_icon(out: Path) -> int:
    """Write ``out`` with one picture per size in APP_ICON_SIZES. Returns the number of sizes."""
    app = _application()
    images = [_to_pillow(app_icon_image(size)) for size in APP_ICON_SIZES]
    out.parent.mkdir(parents=True, exist_ok=True)
    images[-1].save(
        out,
        format="ICO",
        sizes=[(size, size) for size in APP_ICON_SIZES],
        append_images=images[:-1],
    )
    del app  # kept alive until the pictures are drawn and saved
    return len(APP_ICON_SIZES)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the DocSearch app icon (.ico).")
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help="the .ico file to write (default: %(default)s)"
    )
    args = parser.parse_args(argv)
    try:
        count = write_icon(args.out)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ICON FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"ICON OK {args.out} ({count} sizes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
