"""The app as a user has it after the first evening, on the fictional archive (public pictures).

``open_stage`` writes the archive, indexes it (with the real OCR pass for the scanned file),
starts the real background indexer and builds the main window off the screen. The status line,
the numbers and the results in the pictures are therefore the app's own. Everything is removed
at the end. The archive folder has a neutral path, because the Overview shows it (D-095).
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import gui_shots as shots
from PIL import Image
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from shot_base import ENV_QT_SCALE, TICK_S, scale_factor_text
from showcase_docs import build_archive

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import CONFIG_FILE_NAME, ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.gui.app import _make_window
from docsearch.gui.container import GuiContainer, build_gui_container, build_indexer
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.views.main_window import TAB_SEARCH, MainWindow
from docsearch.ocr.base import OcrUnavailableError, find_tesseract_exe
from docsearch.services.container import build_container
from docsearch.services.daemon import DaemonState

DEFAULT_WORK_PARENT = Path("C:/Demo")
ARCHIVE_FOLDER = "Documents"
WINDOW_SIZE = (1280, 720)  # logical pixels: the text stays readable at README width
SCALE = 150
ENV_TESSDATA = "TESSDATA_PREFIX"
IDLE_WAIT_S = 90.0


@dataclass(frozen=True)
class Stage:
    """The running window and what drives it."""

    app: QApplication
    window: MainWindow
    gui: GuiContainer

    def search(self, query: str) -> None:
        """Search for ``query`` on the Search tab."""
        self.window.show_tab(TAB_SEARCH)
        self.gui.search.set_query(query)
        self.gui.search.run()
        shots.settle(self.app)

    def has_result(self, name: str) -> bool:
        """True when a result's file is called ``name``."""
        return self._row_of(name) is not None

    def _row_of(self, name: str) -> int | None:
        model = shots._result_model(shots._result_view(self.window))
        for row in range(model.rowCount()):
            hit = model.hit_at(row)
            if hit is not None and hit.file_path.name == name:
                return row
        return None

    def select(self, name: str) -> None:
        """Select the result whose file is called ``name`` and wait for its preview."""
        row = self._row_of(name)
        if row is None:
            raise DocSearchError("a showcase file is not in the results")
        view = shots._result_view(self.window)
        view.setCurrentIndex(shots._result_model(view).index(row, 0))
        reason = shots._wait_for_preview(self.app, self.gui.preview, shots.WORD_PREVIEW_WAIT_S)
        if reason is not None:
            raise DocSearchError(f"no preview: {reason}")

    def grab(self, *, settled: bool = True) -> Image.Image:
        """The window as a picture: once its timers have run, or at once (``settled=False``)."""
        if settled:
            shots.settle(self.app)
        else:
            self.app.processEvents()
        image = self.window.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        size = (image.width(), image.height())
        pixels = bytes(image.constBits())
        return Image.frombuffer("RGB", size, pixels, "raw", "RGB", image.bytesPerLine(), 1).copy()


def ocr_ready() -> bool:
    """True when Tesseract and a language data folder are there to read the scanned file."""
    try:
        find_tesseract_exe(None)
    except OcrUnavailableError:
        return False
    return bool(os.environ.get(ENV_TESSDATA, "").strip())


@contextmanager
def indexed_archive(
    parent: Path, lang: str, extras: Callable[[Path], None] | None = None
) -> Iterator[tuple[Settings, Path]]:
    """The archive under ``parent``, indexed; yields the settings and the config file.

    ``extras`` may add files to the archive folder before it is indexed.
    """
    parent.mkdir(parents=True, exist_ok=True)
    docs = parent / ARCHIVE_FOLDER
    if docs.exists():
        raise DocSearchError(f"the work folder already has a {ARCHIVE_FOLDER} folder; remove it")
    work = Path(tempfile.mkdtemp(prefix=shots.WORK_PREFIX, dir=parent))
    try:
        os.environ[ENV_DATA_DIR] = str(work / "data")
        shots._quiet_library_logs()
        with_scans = ocr_ready()
        if not with_scans:
            sys.stderr.write("note: no OCR here, so the scanned document is left out\n")
        build_archive(docs, with_scans=with_scans)
        if extras is not None:
            extras(docs)
        # The light theme: "system" would follow a dark Windows and make dark pictures.
        settings = Settings(roots=(docs,), ui_language=lang, theme="light")
        config_file = work / "data" / CONFIG_FILE_NAME  # where the indexer process looks
        config_file.parent.mkdir(parents=True, exist_ok=True)
        write_settings(settings, config_file)
        build_container(settings).indexing.run(RunKind.MANUAL)
        yield settings, config_file
    finally:
        for folder in (work, docs):
            if not shots.remove_work(folder):
                sys.stderr.write(f"warning: could not remove the folder {folder.name}\n")


@contextmanager
def open_stage(
    parent: Path,
    lang: str,
    *,
    size: tuple[int, int] = WINDOW_SIZE,
    scale: int = SCALE,
    extras: Callable[[Path], None] | None = None,
) -> Iterator[Stage]:
    """The main window on the indexed archive, with the background indexer running and idle.

    ``size`` is in logical pixels, ``scale`` in percent; ``extras`` adds files to the archive.
    """
    os.environ[shots.ENV_QT_PLATFORM] = shots.RENDER_PLATFORM
    # Read when the QApplication is created.
    os.environ[ENV_QT_SCALE] = scale_factor_text(scale)
    with indexed_archive(parent, lang, extras) as (settings, config_file):
        indexer = build_indexer()
        try:
            indexer.start()
            _wait_until_idle(indexer)
            app = shots._application(False)
            shots.apply_app_theme(app, settings)
            gui = build_gui_container(settings, config_file=config_file, indexer=indexer)
            gui.catalog.set_language(lang)
            window = _make_window(gui, on_problems_opened=shots._nothing)
            shots._prepare(window, size)
            window.show()
            try:
                yield Stage(app, window, gui)
            finally:
                window.close()
                app.processEvents()
        finally:
            indexer.stop()


def _wait_until_idle(indexer: IndexerProcess) -> None:
    """Wait until the indexer has finished its first pass over the archive."""
    deadline = time.monotonic() + IDLE_WAIT_S
    while indexer.daemon_state() is not DaemonState.IDLE:
        if time.monotonic() >= deadline:
            raise DocSearchError("the background indexer did not become idle")
        time.sleep(TICK_S)
