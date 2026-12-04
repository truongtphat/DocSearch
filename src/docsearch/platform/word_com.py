"""Convert legacy ``.doc`` files to ``.docx`` with Microsoft Word (M4-T02).

Word is driven by a PowerShell child process, so no new dependency is needed. The script opens
the source read-only with macros disabled and no dialogs, saves a ``.docx`` copy to the target
and quits Word. Every process start goes through the injected runner, so tests fake it.

Orphan control: the ``WINWORD.EXE`` processes running before a conversion are recorded. When a
conversion fails or times out, only Word processes that were not in that baseline are stopped,
so a Word window the user had open is never touched. The script reports failures with fixed
tokens on stderr, never with Word's messages, so no document text reaches errors or logs.
"""

from __future__ import annotations

import csv
import io
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError, EncryptedFileError

WORD_KEY = r"SOFTWARE\Classes\Word.Application"
WORD_PROCESS = "WINWORD.EXE"
POWERSHELL = "powershell"
PASSWORD_TOKEN = b"DOCSEARCH_PASSWORD"
DEFAULT_TIMEOUT = 60.0  # for one conversion
LIST_TIMEOUT = (
    10.0  # for tasklist and taskkill, so a short conversion timeout cannot disable cleanup
)
WDFORMAT_DOCX = 16  # wdFormatDocumentDefault: a .docx file in current Word versions
_CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)

CONVERT_SCRIPT = """param(
    [Parameter(Mandatory = $true)][string]$Source,
    [Parameter(Mandatory = $true)][string]$Target
)
$ErrorActionPreference = 'Stop'
$word = $null
$doc = $null
$failed = $false
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $doc = $word.Documents.Open($Source, [ref]$false, [ref]$true, [ref]$false)
    $doc.SaveAs2($Target, 16)
    $doc.Close([ref]0)
    $doc = $null
}
catch {
    $failed = $true
    if ($_.Exception.Message -match 'password') {
        [Console]::Error.Write('DOCSEARCH_PASSWORD')
    }
    else {
        [Console]::Error.Write('DOCSEARCH_CONVERT_FAILED')
    }
}
finally {
    if ($null -ne $doc) { try { $doc.Close([ref]0) } catch { } }
    if ($null -ne $word) { try { $word.Quit([ref]0) } catch { } }
}
if ($failed) { exit 3 }
exit 0
"""


class ConversionError(DocSearchError):
    """Word could not convert the file: not started, timed out, failed or wrote nothing."""


Runner = Callable[[Sequence[str], float], subprocess.CompletedProcess[bytes]]


def _run(argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    """Run a program without a shell and with a timeout; raises ``TimeoutExpired``."""
    return subprocess.run(
        list(argv),
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        check=False,
        shell=False,
        creationflags=_CREATE_NO_WINDOW,
    )


def _word_installed() -> bool:
    """True when the ``Word.Application`` COM class is registered in HKLM."""
    try:
        import winreg  # noqa: PLC0415 - Windows only, so not importable at module level
    except ImportError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, WORD_KEY):
            return True
    except OSError:
        return False


def parse_pids(listing: bytes) -> frozenset[int]:
    """PIDs of ``WINWORD.EXE`` rows in ``tasklist /FO CSV /NH`` output."""
    pids: set[int] = set()
    for row in csv.reader(io.StringIO(listing.decode("utf-8", errors="replace"))):
        if len(row) >= 2 and row[0].casefold() == WORD_PROCESS.casefold() and row[1].isdigit():
            pids.add(int(row[1]))
    return frozenset(pids)


class WordConverter:
    """Converts one file at a time through Word; every process call uses the injected runner."""

    def __init__(
        self,
        run: Runner = _run,
        timeout: float = DEFAULT_TIMEOUT,
        available: Callable[[], bool] = _word_installed,
    ) -> None:
        self._run = run
        self._timeout = timeout
        self._available = available

    def is_available(self) -> bool:
        """True when Word is installed (the ``Word.Application`` registry key exists)."""
        return self._available()

    def convert_to_docx(self, source: Path, target: Path) -> None:
        """Write a ``.docx`` copy of ``source`` to ``target``. The source is never modified.

        Raises ``EncryptedFileError`` for a password-protected file and ``ConversionError`` for
        any other failure. Word processes started by this call are stopped on failure.
        """
        baseline = self._word_pids()
        try:
            with tempfile.TemporaryDirectory(prefix="docsearch-word-") as folder:
                script = Path(folder) / "convert_doc.ps1"
                script.write_text(CONVERT_SCRIPT, encoding="ascii")
                self._convert_with(script, source, target)
        except Exception:
            self._stop_new_word(baseline)
            raise

    def _convert_with(self, script: Path, source: Path, target: Path) -> None:
        argv = [
            POWERSHELL,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-Source",
            str(source.absolute()),
            "-Target",
            str(target.absolute()),
        ]
        completed = self._call(argv, self._timeout, "conversion", path=source)
        if completed.returncode != 0:
            if PASSWORD_TOKEN in completed.stderr:
                raise EncryptedFileError("file is password-protected", path=source)
            raise ConversionError("Word could not convert the file", path=source)
        if not target.is_file() or target.stat().st_size == 0:
            raise ConversionError("Word wrote no output", path=source)

    def _call(
        self,
        argv: list[str],
        timeout: float,
        what: str,
        *,
        path: Path | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        """Run one program through the runner; timeouts and start failures become errors."""
        try:
            return self._run(argv, timeout)
        except subprocess.TimeoutExpired as exc:
            raise ConversionError(f"Word {what} timed out", path=path) from exc
        except OSError as exc:
            raise ConversionError(f"Word {what} could not be started", path=path) from exc

    def _word_pids(self) -> frozenset[int]:
        """PIDs of running ``WINWORD.EXE`` processes. Raises if the list cannot be read."""
        argv = ["tasklist", "/FI", f"IMAGENAME eq {WORD_PROCESS}", "/FO", "CSV", "/NH"]
        completed = self._call(argv, LIST_TIMEOUT, "process listing")
        if completed.returncode != 0:
            raise ConversionError("Word processes could not be listed")
        return parse_pids(completed.stdout)

    def _stop_new_word(self, baseline: frozenset[int]) -> None:
        """Kill Word processes that started after ``baseline`` was taken, and no others."""
        for pid in sorted(self._word_pids() - baseline):
            self._call(["taskkill", "/PID", str(pid), "/F"], LIST_TIMEOUT, "stop")
