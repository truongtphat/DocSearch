"""Convert legacy ``.doc`` files to ``.docx`` with LibreOffice (M4-T03).

LibreOffice is the fallback for ``.doc`` when Word is missing or fails. ``soffice`` runs headless
in a child process with an isolated user profile per call, no shell, and a timeout. The source is
copied into the temporary folder first, so LibreOffice never writes a lock file next to the user's
file. Only LibreOffice processes started by the call are stopped on failure or timeout; a
LibreOffice window the user has open is never touched. Messages never contain document text.
Every process call goes through the injected runner, so tests fake it.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path

from docsearch.platform.office_convert import (
    ConversionError,
    Runner,
    call_process,
    run_process,
    running_pids,
    stop_pids,
)

PROGRAM_NAME = "soffice"
PROGRAM_PATH = Path("LibreOffice") / "program" / "soffice.exe"
PROGRAM_VARIABLES = ("ProgramFiles", "ProgramFiles(x86)")
PROCESS_IMAGES = ("soffice.exe", "soffice.bin")
STAGED_NAME = "input.doc"
OUTPUT_NAME = "input.docx"
CONVERT_FILTER = "docx:MS Word 2007 XML"
DEFAULT_TIMEOUT = 120.0  # for one conversion

Locator = Callable[[], Path | None]
Which = Callable[[str], str | None]


def locate_soffice(
    environ: Mapping[str, str],
    which: Which,
) -> Path | None:
    """Find ``soffice.exe``: the PATH first, then the Program Files folders; None if absent."""
    found = which(PROGRAM_NAME)
    if found is not None and Path(found).is_file():
        return Path(found)
    for variable in PROGRAM_VARIABLES:
        base = environ.get(variable)
        if base:
            candidate = Path(base) / PROGRAM_PATH
            if candidate.is_file():
                return candidate
    return None


def find_soffice() -> Path | None:
    """``locate_soffice`` on the real environment and PATH."""
    return locate_soffice(os.environ, shutil.which)


class LibreOfficeConverter:
    """Converts one file at a time through LibreOffice; every process call uses the runner."""

    def __init__(
        self,
        run: Runner = run_process,
        timeout: float = DEFAULT_TIMEOUT,
        locate: Locator = find_soffice,
    ) -> None:
        self._run = run
        self._timeout = timeout
        self._locate = locate

    def is_available(self) -> bool:
        """True when ``soffice.exe`` can be found."""
        return self._locate() is not None

    def convert_to_docx(self, source: Path, target: Path) -> None:
        """Write a ``.docx`` copy of ``source`` to ``target``. The source is never modified.

        Raises ``ConversionError`` when LibreOffice is missing, fails, times out or writes
        nothing. LibreOffice processes started by this call are stopped on failure.
        """
        program = self._locate()
        if program is None:
            raise ConversionError("LibreOffice is not installed", path=source)
        baseline = self._office_pids()
        with tempfile.TemporaryDirectory(
            prefix="docsearch-lo-", ignore_cleanup_errors=True
        ) as folder:
            try:
                produced = self._convert(program, source, Path(folder))
                _move_output(produced, target, source)
            except Exception:
                self._stop_new(baseline)
                raise

    def _convert(self, program: Path, source: Path, folder: Path) -> Path:
        """Run ``soffice`` on a staged copy in ``folder``; return the file it wrote."""
        profile = folder / "profile"
        outdir = folder / "out"
        inbox = folder / "in"
        for directory in (profile, outdir, inbox):
            directory.mkdir()
        staged = inbox / STAGED_NAME
        _stage_copy(source, staged)
        argv = [
            str(program),
            f"-env:UserInstallation={profile.absolute().as_uri()}",
            "--headless",
            "--norestore",
            "--nolockcheck",
            "--convert-to",
            CONVERT_FILTER,
            "--outdir",
            str(outdir),
            str(staged),
        ]
        completed = call_process(
            self._run, argv, self._timeout, "LibreOffice conversion", path=source
        )
        produced = outdir / OUTPUT_NAME
        if completed.returncode != 0 or not produced.is_file() or produced.stat().st_size == 0:
            raise ConversionError("LibreOffice could not convert the file", path=source)
        return produced

    def _office_pids(self) -> frozenset[int]:
        """PIDs of running LibreOffice processes. Raises if the list cannot be read."""
        pids: set[int] = set()
        for image in PROCESS_IMAGES:
            pids.update(running_pids(self._run, image, "LibreOffice"))
        return frozenset(pids)

    def _stop_new(self, baseline: frozenset[int]) -> None:
        """Kill LibreOffice processes that started after ``baseline`` was taken, and no others."""
        stop_pids(self._run, self._office_pids() - baseline, "LibreOffice")


def _stage_copy(source: Path, staged: Path) -> None:
    try:
        shutil.copyfile(source, staged)
    except OSError as exc:
        raise ConversionError("source could not be copied for conversion", path=source) from exc


def _move_output(produced: Path, target: Path, source: Path) -> None:
    try:
        shutil.move(str(produced), str(target))
    except OSError as exc:
        raise ConversionError("converted file could not be stored", path=source) from exc
