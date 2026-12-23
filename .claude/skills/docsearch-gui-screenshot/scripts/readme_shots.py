"""Take the public README pictures of the desktop app on the fictional showcase archive.

Needs the project venv, and Tesseract with ``TESSDATA_PREFIX`` for the scanned document::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/readme_shots.py \
        --out docs/img/gui

Writes ``readme-search.png``, ``readme-word-preview.png`` and ``readme-overview.png``, each with
rounded corners and a thin border so it stands out on a white page. Exit codes: 0 all written,
1 failed run, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from showcase_stage import DEFAULT_WORK_PARENT, Stage, open_stage
from showcase_text import ACCOUNTING_SERVICE, EQUIPMENT

from docsearch.common.errors import DocSearchError
from docsearch.gui.views.main_window import TAB_OVERVIEW

QUERY = "hợp đồng"
RADIUS = 18
BORDER = (203, 213, 225)
SMOOTH = 4  # the corner mask is drawn this much larger, then reduced


def framed(image: Image.Image) -> Image.Image:
    """``image`` with transparent rounded corners and a thin border."""
    big = (image.width * SMOOTH, image.height * SMOOTH)
    mask = Image.new("L", big, 0)
    box = (0, 0, big[0] - 1, big[1] - 1)
    ImageDraw.Draw(mask).rounded_rectangle(box, RADIUS * SMOOTH, fill=255)
    line = Image.new("L", big, 0)
    ImageDraw.Draw(line).rounded_rectangle(box, RADIUS * SMOOTH, outline=255, width=2 * SMOOTH)
    result = image.convert("RGB")
    result.paste(BORDER, (0, 0), line.resize(image.size, Image.Resampling.LANCZOS))
    result.putalpha(mask.resize(image.size, Image.Resampling.LANCZOS))
    return result


def _save(image: Image.Image, out: Path, name: str) -> None:
    path = out / name
    framed(image).save(path, optimize=True)
    print(f"OK {name} {image.width}x{image.height} {path.stat().st_size // 1024} KB")


def take(stage: Stage, out: Path) -> None:
    """The three pictures, in the order a user meets the screens."""
    stage.search(QUERY)
    stage.select(Path(EQUIPMENT.path).name)
    _save(stage.grab(), out, "readme-search.png")
    stage.select(Path(ACCOUNTING_SERVICE.path).name)
    _save(stage.grab(), out, "readme-word-preview.png")
    stage.window.show_tab(TAB_OVERVIEW)
    _save(stage.grab(), out, "readme-overview.png")


def build_parser() -> argparse.ArgumentParser:
    """The command line of the README picture tool."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="folder for the PNG files")
    parser.add_argument("--lang", choices=shots.LANGUAGES, default="en", help="UI language")
    parser.add_argument(
        "--work-parent", type=Path, default=DEFAULT_WORK_PARENT, help="folder for the temp archive"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool; returns the process exit code."""
    args = build_parser().parse_args(argv)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    try:
        with open_stage(args.work_parent, args.lang) as stage:
            take(stage, out)
    except DocSearchError as exc:
        sys.stderr.write(f"readme pictures failed: {exc}\n")
        return shots.EXIT_FAIL
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
