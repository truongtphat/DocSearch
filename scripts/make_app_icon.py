"""Write the app or installer icon as a multi-size Windows .ico file (M10-T09, D-096).

The pictures are the owner's design, kept as PNG files: the app icon in
``src/docsearch/gui/resources/icons`` (a simplified picture for 32 px and below, see
docsearch.gui.icon_files) and the installer icon in ``build/assets/installer-icon.png``. Every
size is scaled from them on its own. The .ico files are build inputs: scripts/build.ps1 and
scripts/installer.ps1 write them to build/icon/, which git ignores.

Run from the repository root with the project venv:
    .venv\\Scripts\\python scripts/make_app_icon.py [--kind app|installer] [--out FILE.ico]

Exit 0 when the file is written; exit 1 with a message on stderr otherwise.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from docsearch.gui.icon_files import APP_ICON_SIZES, icon_source

ROOT = Path(__file__).resolve().parents[1]
INSTALLER_SOURCE = ROOT / "build" / "assets" / "installer-icon.png"
DEFAULT_OUT = {
    "app": ROOT / "build" / "icon" / "DocSearch.ico",
    "installer": ROOT / "build" / "icon" / "DocSearch-Setup.ico",
}


def _installer_source(size: int) -> Path:
    del size  # one picture for every size
    return INSTALLER_SOURCE


SOURCES: dict[str, Callable[[int], Path]] = {"app": icon_source, "installer": _installer_source}


def _picture(path: Path, size: int) -> Image.Image:
    """``path`` scaled to ``size`` x ``size`` as RGBA."""
    with Image.open(path) as opened:
        return opened.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def write_icon(out: Path, kind: str = "app") -> int:
    """Write ``out`` with one picture per size in APP_ICON_SIZES. Returns the number of sizes."""
    source = SOURCES[kind]
    images = [_picture(source(size), size) for size in APP_ICON_SIZES]
    out.parent.mkdir(parents=True, exist_ok=True)
    # Pillow writes the sizes from the largest picture unless each one is given: pass them all.
    images[-1].save(
        out,
        format="ICO",
        sizes=[(size, size) for size in APP_ICON_SIZES],
        append_images=images[:-1],
    )
    return len(APP_ICON_SIZES)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the DocSearch app or installer icon (.ico)."
    )
    parser.add_argument("--kind", choices=sorted(SOURCES), default="app", help="which icon")
    parser.add_argument("--out", type=Path, help="the .ico file to write (default: build/icon/)")
    args = parser.parse_args(argv)
    out: Path = args.out or DEFAULT_OUT[args.kind]
    try:
        count = write_icon(out, args.kind)
    except (OSError, ValueError) as exc:
        print(f"ICON FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"ICON OK {out} ({count} sizes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
