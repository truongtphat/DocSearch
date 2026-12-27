"""Record the short README demo GIF of the desktop app on the fictional screenshot corpus.

Needs the project venv (it imports ``docsearch``, ``docsearch_testkit`` and Pillow)::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/demo_gif.py \
        --out docs/img/gui/readme-demo.gif

Frames: the empty Search tab, "hop dong" typed without accents, the results, then the preview of a
PDF, a Word file and a scanned file read by OCR. The fictional archive, the window and the clean-up
come from ``showcase_stage.py``; the folder shown is under ``--work-parent`` (default ``C:/Demo``),
so no machine path is in the picture (D-095).
Exit codes: 0 written, 1 failed run (no result or preview), 2 bad arguments.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from showcase_stage import DEFAULT_WORK_PARENT, Stage, open_stage
from showcase_text import ACCOUNTING_SERVICE, EQUIPMENT, SIGNED_ANNEX

from docsearch.common.errors import DocSearchError
from docsearch.gui.views.main_window import TAB_SEARCH

QUERY = "hop dong"
PREVIEWS = (EQUIPMENT, ACCOUNTING_SERVICE, SIGNED_ANNEX)
DEFAULT_WIDTH = 1200
COLOURS = 255
CHUNK = 4096  # colours compared at a time
EXACT_COLOURS = 96  # of COLOURS: kept as they are, so white stays white
START_MS = 1000  # the first frame
TYPE_MS = 130  # each typed letter
RESULTS_MS = 1800
PREVIEW_MS = 2800
BORDER = (203, 213, 225)  # so a white window has an edge on a white page
EXIT_USAGE = 2


@dataclass(frozen=True)
class Frame:
    """One GIF frame and how long it stays."""

    image: Image.Image
    ms: int


def typing_steps(query: str) -> list[str]:
    """The text in the box after each typed letter: ``"abc"`` → ``["a", "ab", "abc"]``."""
    return [query[:i] for i in range(1, len(query) + 1)]


def scaled(image: Image.Image, width: int) -> Image.Image:
    """``image`` resized to ``width`` keeping its aspect ratio (never enlarged)."""
    if image.width <= width:
        return image
    height = round(image.height * width / image.width)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def bordered(image: Image.Image) -> Image.Image:
    """``image`` with a thin border drawn over its outermost pixels."""
    result = image.copy()
    box = (0, 0, image.width - 1, image.height - 1)
    ImageDraw.Draw(result).rectangle(box, outline=BORDER, width=1)
    return result


def _codes(image: Image.Image) -> np.ndarray:
    """Each pixel of an RGB image as one number: far faster to sort than rows of three."""
    rgb = np.asarray(image).reshape(-1, 3).astype(np.uint32)
    return (rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2]


def _colours(codes: np.ndarray) -> np.ndarray:
    """The RGB rows of ``_codes`` numbers."""
    return np.stack([codes >> 16, (codes >> 8) & 255, codes & 255], axis=1).astype(np.uint8)


def shared_palette(images: Sequence[Image.Image]) -> np.ndarray:
    """At most ``COLOURS`` RGB rows for all ``images``.

    First the most used colours, exactly, so the white cards stay white. Then, one by one, the
    colour farthest from every colour chosen so far, so a small mark such as the green status
    dot keeps its colour; a median cut would merge it into the greys.
    """
    codes, counts = np.unique(np.concatenate([_codes(i) for i in images]), return_counts=True)
    colours = _colours(codes)
    order = np.argsort(-counts, kind="stable")
    chosen = [colours[i] for i in order[:EXACT_COLOURS]]
    points = colours.astype(np.int32)
    distance = np.full(len(points), np.iinfo(np.int32).max, dtype=np.int32)
    for colour in chosen:
        distance = np.minimum(distance, ((points - colour.astype(np.int32)) ** 2).sum(axis=1))
    while len(chosen) < COLOURS and distance.max() > 0:
        farthest = int(distance.argmax())
        chosen.append(colours[farthest])
        distance = np.minimum(distance, ((points - points[farthest]) ** 2).sum(axis=1))
    return np.array(chosen, dtype=np.uint8)


def to_palette(image: Image.Image, palette: np.ndarray) -> Image.Image:
    """``image`` with each pixel set to its nearest colour of ``palette``."""
    codes, inverse = np.unique(_codes(image), return_inverse=True)
    colours = _colours(codes)
    nearest = np.empty(len(colours), dtype=np.uint8)
    for start in range(0, len(colours), CHUNK):
        part = colours[start : start + CHUNK, None, :].astype(np.int32)
        distance = ((part - palette[None, :, :].astype(np.int32)) ** 2).sum(axis=2)
        nearest[start : start + CHUNK] = distance.argmin(axis=1)
    result = Image.fromarray(nearest[inverse.reshape(-1)].reshape(image.height, image.width))
    result.putpalette(palette.tobytes())
    return result


def write_gif(frames: Sequence[Frame], out: Path) -> int:
    """Write ``frames`` as a looping GIF with one shared palette; return its size in bytes."""
    if not frames:
        raise ValueError("no frames")
    # One palette from every frame, so no colour of any frame is lost.
    palette = shared_palette([f.image for f in frames])
    paletted = [to_palette(f.image, palette) for f in frames]
    out.parent.mkdir(parents=True, exist_ok=True)
    paletted[0].save(
        out,
        save_all=True,
        append_images=paletted[1:],
        duration=[f.ms for f in frames],
        loop=0,
        optimize=True,
    )
    return out.stat().st_size


def build_parser() -> argparse.ArgumentParser:
    """The command line of the demo recorder."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="GIF file to write")
    parser.add_argument("--lang", choices=shots.LANGUAGES, default="en", help="UI language")
    parser.add_argument(
        "--work-parent",
        type=Path,
        default=DEFAULT_WORK_PARENT,
        help="folder for the temp archive; its path shows in the app",
    )
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="GIF width in pixels")
    return parser


def play(stage: Stage, width: int) -> list[Frame]:
    """The demo: the query typed without accents, the results, then three kinds of preview."""
    frames: list[Frame] = []

    def shoot(ms: int, *, settled: bool = True) -> None:
        frames.append(Frame(stage.grab(settled=settled), ms))

    stage.window.show_tab(TAB_SEARCH)
    shoot(START_MS)
    for text in typing_steps(QUERY):
        stage.gui.search.set_query(text)
        shoot(TYPE_MS, settled=False)  # typed quickly: no search starts in between
    stage.search(QUERY)
    shoot(RESULTS_MS)
    for doc in PREVIEWS:
        name = Path(doc.path).name
        if doc.scanned and not stage.has_result(name):
            continue  # recorded without OCR: open_stage has said so
        stage.select(name)
        shoot(PREVIEW_MS)
    # Scaled at the end: between two letters it would take long enough for a search to start.
    return [Frame(bordered(scaled(f.image, width)), f.ms) for f in frames]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the recorder; returns the process exit code."""
    args = build_parser().parse_args(argv)
    if args.width < 200:
        sys.stderr.write("--width must be at least 200\n")
        return EXIT_USAGE
    try:
        with open_stage(args.work_parent, args.lang) as stage:
            frames = play(stage, args.width)
    except DocSearchError as exc:
        sys.stderr.write(f"demo run failed: {exc}\n")
        return shots.EXIT_FAIL
    out: Path = args.out
    size = write_gif(frames, out)
    print(f"OK {out.name} {len(frames)} frames {size // 1024} KB")
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
