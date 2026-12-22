"""Record the short README demo GIF of the desktop app on the fictional screenshot corpus.

Needs the project venv (it imports ``docsearch``, ``docsearch_testkit`` and Pillow)::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/demo_gif.py \
        --out docs/img/gui/readme-demo.gif

Frames: the empty Search tab, a word typed one letter at a time, the results, the first PDF result
with its preview, the first Word result with its preview. The corpus and the window come from
``gui_shots.py``. The work folder goes under ``--work-parent`` (default ``C:/Demo``), so result
rows show a neutral folder and no machine path (D-095); it is removed at the end.
Exit codes: 0 written, 1 failed run (no result or preview), 2 bad arguments.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.gui.app import _make_window
from docsearch.gui.container import build_gui_container, build_indexer
from docsearch.gui.views.main_window import TAB_SEARCH, MainWindow
from docsearch.services.indexing import IndexingService

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots

DEFAULT_WORK_PARENT = Path("C:/Demo")
DEFAULT_WIDTH = 960
COLOURS = 255
HOLD_MS = 1800  # the first frame
TYPE_MS = 250  # each typed letter
RESULTS_MS = 1500
PREVIEW_MS = 2600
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


def write_gif(frames: Sequence[Frame], out: Path) -> int:
    """Write ``frames`` as a looping GIF with one shared palette; return its size in bytes."""
    if not frames:
        raise ValueError("no frames")
    width = max(f.image.width for f in frames)
    sheet = Image.new("RGB", (width, sum(f.image.height for f in frames)))
    top = 0
    for f in frames:  # one palette from every frame, so no colour of any frame is lost
        sheet.paste(f.image, (0, top))
        top += f.image.height
    palette = sheet.quantize(colors=COLOURS, method=Image.Quantize.MEDIANCUT)
    paletted = [f.image.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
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
        help="folder for the temp corpus; its path shows in the result rows",
    )
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="GIF width in pixels")
    return parser


class Recorder:
    """Drives the screenshot window and collects frames."""

    def __init__(self, app: QApplication, window: MainWindow, width: int) -> None:
        self.app, self.window, self.width = app, window, width
        self.frames: list[Frame] = []

    def grab(self, ms: int) -> None:
        shots.settle(self.app)
        image = self.window.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        size = (image.width(), image.height())
        pixels = bytes(image.constBits())
        frame = Image.frombuffer("RGB", size, pixels, "raw", "RGB", image.bytesPerLine(), 1)
        self.frames.append(Frame(scaled(frame, self.width), ms))


def _recording_settings(docs: Path, lang: str) -> Settings:
    """The settings of the recording: the light theme, as the README pictures are (M14-T21).

    "system" would follow the Windows app mode, so a dark Windows would record a dark demo.
    """
    return Settings(roots=(docs,), ui_language=lang, theme="light")


def _start_app(settings: Settings) -> QApplication:
    """The Qt application with the app's fonts and theme, as the app starts it (M14-T21)."""
    app = shots._application(False)
    shots.apply_app_theme(app, settings)
    return app


def record(work: Path, lang: str, width: int) -> list[Frame] | None:
    """Build and index the corpus, play the demo, return the frames (None when a step fails)."""
    os.environ[ENV_DATA_DIR] = str(work / "data")
    os.environ[shots.ENV_QT_PLATFORM] = shots.RENDER_PLATFORM
    shots._quiet_library_logs()
    docs = work / "docs"
    words = shots.build_corpus(work, docs)
    settings = _recording_settings(docs, lang)
    config_file = work / "config.toml"
    write_settings(settings, config_file)
    IndexingService(settings).run(RunKind.MANUAL)
    shots.queue_scanned_pages()
    app = _start_app(settings)
    gui = build_gui_container(settings, config_file=config_file, indexer=build_indexer())
    gui.catalog.set_language(lang)
    window = _make_window(gui, on_problems_opened=shots._nothing)
    shots._prepare(window, shots.DEFAULT_SIZE)
    window.show()
    rec = Recorder(app, window, width)
    try:
        rec.grab(HOLD_MS)
        window.show_tab(TAB_SEARCH)
        for text in typing_steps(words.pdf):
            gui.search.set_query(text)
            rec.grab(TYPE_MS)
        gui.search.run()
        rec.grab(RESULTS_MS)
        cases = (
            (shots.PDF_SUFFIX, shots.PDF_PREVIEW_WAIT_S),
            (shots.DOCX_SUFFIX, shots.WORD_PREVIEW_WAIT_S),
        )
        for suffix, wait_s in cases:
            view = shots._result_view(window)
            row = shots._wait_for_row(app, view, suffix, shots.ROW_WAIT_S)
            if row is None:
                print(f"NO-RESULT {suffix}")
                return None
            view.setCurrentIndex(shots._result_model(view).index(row, 0))
            reason = shots._wait_for_preview(app, gui.preview, wait_s)
            if reason is not None:
                print(f"PREVIEW-FAILED {suffix} {reason}")
                return None
            rec.grab(PREVIEW_MS)
        return rec.frames
    finally:
        window.close()
        app.processEvents()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the recorder; returns the process exit code."""
    args = build_parser().parse_args(argv)
    if args.width < 200:
        sys.stderr.write("--width must be at least 200\n")
        return EXIT_USAGE
    parent: Path = args.work_parent
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=shots.WORK_PREFIX, dir=parent))
    try:
        frames = record(work, args.lang, args.width)
    except DocSearchError as exc:
        sys.stderr.write(f"demo run failed: {exc}\n")
        return shots.EXIT_FAIL
    finally:
        if not shots.remove_work(work):
            sys.stderr.write(f"warning: could not remove the work folder {work.name}\n")
    if frames is None:
        return shots.EXIT_FAIL
    out: Path = args.out
    size = write_gif(frames, out)
    print(f"OK {out.name} {len(frames)} frames {size // 1024} KB")
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
