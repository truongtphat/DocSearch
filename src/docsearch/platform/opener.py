"""Open a file in the user's viewer, or show it in Explorer (M2-T11).

This is the only module that starts processes or calls the shell for documents. A PDF opens at
its page in SumatraPDF when that program is on PATH, in the per-user folder or in Program
Files; anything else opens with the default viewer. The process runner and the shell call are
injected, so tests fake them and never start a program.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError

SUMATRA_NAME = "SumatraPDF"
SUMATRA_EXE = "SumatraPDF.exe"
SUMATRA_FOLDER_VARIABLES: tuple[str, ...] = ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)")
VIEWER_SUMATRA = "SumatraPDF"
VIEWER_DEFAULT = "default"
VIEWER_EXPLORER = "explorer"

Runner = Callable[[Sequence[str]], None]
StartFile = Callable[[str], None]
StartCommand = Callable[[str], None]
ViewerLocator = Callable[[], Path | None]
EXPLORER = "explorer"


class PrintUnavailableError(DocSearchError):
    """This opener was built without a way to print (only the desktop app builds one)."""


class FileOpener(Protocol):
    """What the services need from the platform: open at a page, or show in the folder."""

    def open_at_page(self, path: Path, page: int) -> str:
        """Open ``path`` at ``page``. Returns the name of the viewer used."""
        ...

    def show_in_folder(self, path: Path) -> None:
        """Select ``path`` in an Explorer window."""
        ...


class FileShell(Protocol):
    """What the desktop actions need from the platform: print a file, or select it in Explorer."""

    def print_file(self, path: Path) -> None:
        """Send ``path`` to the printer with the program that opens it."""
        ...

    def reveal(self, path: Path) -> None:
        """Select ``path`` in an Explorer window."""
        ...


def explorer_select_command(path: Path) -> str:
    """The command line that makes Explorer select ``path``: ``explorer /select,"<path>"``.

    Explorer reads its own command line and does not follow the C runtime quoting rules. An
    argument list is joined by ``subprocess.list2cmdline``, which wraps ``/select,<path>`` in
    quotes when the path has a space and escapes inner quotes as ``\\"``; Explorer then opens
    Documents instead. So the command line is built here and must be started as one string.
    Only the path is quoted, which also covers commas (Explorer's argument separator).
    """
    return f'{EXPLORER} /select,"{path.absolute()}"'


def find_sumatra(
    environ: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> Path | None:
    """SumatraPDF from PATH, else the per-user folder (%LOCALAPPDATA%), else Program Files.

    Returns ``None`` when it is not found anywhere.
    """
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


def _spawn_command(command: str) -> None:
    """Start a program from a ready command line, passed to Windows unchanged (never a shell)."""
    subprocess.Popen(command, close_fds=True)


class WindowsOpener:
    """Opens documents with the injected runner, shell start and viewer locator."""

    def __init__(
        self,
        *,
        run: Runner,
        start_file: StartFile,
        find_viewer: ViewerLocator,
        start_command: StartCommand,
        start_print: StartFile | None = None,
    ) -> None:
        self._run = run
        self._start_command = start_command
        self._start_file = start_file
        self._find_viewer = find_viewer
        self._start_print = start_print

    def open_at_page(self, path: Path, page: int) -> str:
        """SumatraPDF at ``page`` for PDFs when it is installed, else the default viewer."""
        viewer = self._find_viewer()
        if viewer is not None and path.suffix.lower() == ".pdf":
            self._run([str(viewer), "-page", str(page), str(path)])
            return VIEWER_SUMATRA
        self._start_file(str(path))
        return VIEWER_DEFAULT

    def show_in_folder(self, path: Path) -> None:
        """Open Explorer with ``path`` selected (``explorer_select_command``)."""
        self._start_command(explorer_select_command(path))

    def reveal(self, path: Path) -> None:
        """Open Explorer with ``path`` selected; the same as :meth:`show_in_folder`."""
        self.show_in_folder(path)

    def print_file(self, path: Path) -> None:
        """Print ``path`` with the shell's print verb (``os.startfile(path, "print")``)."""
        if self._start_print is None:
            raise PrintUnavailableError("printing is not available here", path=path)
        self._start_print(str(path))


def _shell_print(path: str) -> None:
    os.startfile(path, "print")


def default_opener() -> WindowsOpener:
    """The opener for the real desktop: subprocess, ``os.startfile`` and :func:`find_sumatra`."""
    return WindowsOpener(
        run=_spawn,
        start_file=os.startfile,
        find_viewer=find_sumatra,
        start_command=_spawn_command,
        start_print=_shell_print,
    )
