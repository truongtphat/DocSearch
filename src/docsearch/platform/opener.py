"""Open a file in the user's viewer, or show it in Explorer (M2-T11).

This is the only module that starts processes or calls the shell for documents. A PDF opens at
its page in SumatraPDF when that program is on PATH or in Program Files; anything else opens
with the default viewer. The process runner and the shell call are injected, so tests fake
them and never start a program.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol

SUMATRA_NAME = "SumatraPDF"
SUMATRA_EXE = "SumatraPDF.exe"
SUMATRA_FOLDER_VARIABLES: tuple[str, ...] = ("ProgramFiles", "ProgramFiles(x86)")
VIEWER_SUMATRA = "SumatraPDF"
VIEWER_DEFAULT = "default"
VIEWER_EXPLORER = "explorer"

Runner = Callable[[Sequence[str]], None]
StartFile = Callable[[str], None]
ViewerLocator = Callable[[], Path | None]


class FileOpener(Protocol):
    """What the services need from the platform: open at a page, or show in the folder."""

    def open_at_page(self, path: Path, page: int) -> str:
        """Open ``path`` at ``page``. Returns the name of the viewer used."""
        ...

    def show_in_folder(self, path: Path) -> None:
        """Select ``path`` in an Explorer window."""
        ...


def find_sumatra(
    environ: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> Path | None:
    """SumatraPDF from PATH, else from the Program Files folders; ``None`` when absent."""
    on_path = which(SUMATRA_NAME)
    if on_path:
        return Path(on_path)
    values = os.environ if environ is None else environ
    for variable in SUMATRA_FOLDER_VARIABLES:
        base = values.get(variable)
        if base:
            candidate = Path(base) / SUMATRA_NAME / SUMATRA_EXE
            if candidate.is_file():
                return candidate
    return None


def _spawn(argv: Sequence[str]) -> None:
    """Start a program without waiting for it. Arguments are passed as a list, never a shell."""
    subprocess.Popen(list(argv), close_fds=True)


class WindowsOpener:
    """Opens documents with the injected runner, shell start and viewer locator."""

    def __init__(
        self,
        *,
        run: Runner,
        start_file: StartFile,
        find_viewer: ViewerLocator,
    ) -> None:
        self._run = run
        self._start_file = start_file
        self._find_viewer = find_viewer

    def open_at_page(self, path: Path, page: int) -> str:
        """SumatraPDF at ``page`` for PDFs when it is installed, else the default viewer."""
        viewer = self._find_viewer()
        if viewer is not None and path.suffix.lower() == ".pdf":
            self._run([str(viewer), "-page", str(page), str(path)])
            return VIEWER_SUMATRA
        self._start_file(str(path))
        return VIEWER_DEFAULT

    def show_in_folder(self, path: Path) -> None:
        """Open Explorer with ``path`` selected."""
        self._run(["explorer", f"/select,{path}"])


def default_opener() -> WindowsOpener:
    """The opener for the real desktop: subprocess, ``os.startfile`` and :func:`find_sumatra`."""
    return WindowsOpener(
        run=_spawn,
        start_file=os.startfile,
        find_viewer=find_sumatra,
    )
