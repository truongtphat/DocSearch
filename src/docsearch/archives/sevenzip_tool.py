"""Finding and running the 7-Zip console program (M9-T07, D-073).

The program is ``7z.exe`` with its ``7z.dll``, bundled inside the app. It only ever runs with an
argument list (never through a shell), with stdin closed so it cannot wait for a password, and
without a console window.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import ArchiveTimeoutError

SEVENZIP_SUBDIR = ("tools", "7zip")
SEVENZIP_EXE = "7z.exe"
PROGRAM_FOLDER_NAME = "7-Zip"
LIST_TIMEOUT = 60.0
EXTRACT_BASE_SECONDS = 120.0
EXTRACT_FLOOR_BYTES_PER_SECOND = 5 * 1024**2
_NO_WINDOW_FLAG = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True, slots=True)
class RunResult:
    """Exit code and captured output of one 7-Zip run."""

    returncode: int
    stdout: str
    stderr: str


Runner = Callable[[Sequence[str], float], RunResult]


def _program_candidates(environ: Mapping[str, str]) -> list[Path]:
    candidates: list[Path] = []
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        folder = environ.get(variable, "")
        if folder:
            candidates.append(Path(folder) / PROGRAM_FOLDER_NAME / SEVENZIP_EXE)
    return candidates


def find_7z(
    resource: Path,
    environ: Mapping[str, str],
    which: Callable[[str], str | None] = shutil.which,
) -> Path | None:
    """The first 7-Zip console program found, or ``None``.

    Order: the bundled copy under ``resource/tools/7zip``, then ``7z`` on the PATH, then the
    64-bit and 32-bit Program Files installs.
    """
    bundled = resource.joinpath(*SEVENZIP_SUBDIR, SEVENZIP_EXE)
    on_path = which("7z")
    candidates = [bundled]
    if on_path:
        candidates.append(Path(on_path))
    candidates.extend(_program_candidates(environ))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def extract_timeout(archive_bytes: int) -> float:
    """Seconds allowed for an extraction: a base plus the time at a 5 MB/s floor rate."""
    return EXTRACT_BASE_SECONDS + archive_bytes / EXTRACT_FLOOR_BYTES_PER_SECOND


def run_hidden(argv: Sequence[str], timeout: float) -> RunResult:
    """Run ``argv`` with stdin closed, output captured as UTF-8 and no console window.

    A run that exceeds ``timeout`` is stopped and raises ``ArchiveTimeoutError``. The output
    is returned to the caller only; it is never logged here.
    """
    try:
        completed = subprocess.run(
            list(argv),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_NO_WINDOW_FLAG,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ArchiveTimeoutError("7-Zip did not finish in time") from exc
    return RunResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )
