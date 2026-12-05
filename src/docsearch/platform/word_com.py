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

import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from docsearch.common.errors import EncryptedFileError
from docsearch.platform.office_convert import (
    ConversionError,
    Runner,
    call_process,
    running_pids,
    stop_pids,
)
from docsearch.platform.office_convert import parse_pids as _parse_pids
from docsearch.platform.office_convert import run_process as _run

__all__ = ["ConversionError", "WordConverter", "parse_pids"]

WORD_KEY = r"SOFTWARE\Classes\Word.Application"
WORD_PROCESS = "WINWORD.EXE"
POWERSHELL = "powershell"
PASSWORD_TOKEN = b"DOCSEARCH_PASSWORD"
DEFAULT_TIMEOUT = 60.0  # for one conversion
WDFORMAT_DOCX = 16  # wdFormatDocumentDefault: a .docx file in current Word versions
WDFORMAT_PDF = 17  # wdFormatPDF: a PDF rendering of the document (M8-T13)

CONVERT_SCRIPT = """param(
    [Parameter(Mandatory = $true)][string]$Source,
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][int]$Format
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
    $doc.SaveAs2($Target, [int]$Format)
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
    return _parse_pids(listing, WORD_PROCESS)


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
        self._convert(source, target, WDFORMAT_DOCX)

    def convert_to_pdf(self, source: Path, target: Path) -> None:
        """Write a PDF rendering of ``source`` to ``target`` (M8-T13). Same safety as above.

        The source is opened read-only with macros disabled, as for ``convert_to_docx``.
        """
        self._convert(source, target, WDFORMAT_PDF)

    def _convert(self, source: Path, target: Path, save_format: int) -> None:
        baseline = self._word_pids()
        try:
            with tempfile.TemporaryDirectory(prefix="docsearch-word-") as folder:
                script = Path(folder) / "convert_doc.ps1"
                script.write_text(CONVERT_SCRIPT, encoding="ascii")
                self._convert_with(script, source, target, save_format)
        except Exception:
            self._stop_new_word(baseline)
            raise

    def _convert_with(self, script: Path, source: Path, target: Path, save_format: int) -> None:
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
            "-Format",
            str(save_format),
        ]
        completed: subprocess.CompletedProcess[bytes] = call_process(
            self._run, argv, self._timeout, "Word conversion", path=source
        )
        if completed.returncode != 0:
            if PASSWORD_TOKEN in completed.stderr:
                raise EncryptedFileError("file is password-protected", path=source)
            raise ConversionError("Word could not convert the file", path=source)
        if not target.is_file() or target.stat().st_size == 0:
            raise ConversionError("Word wrote no output", path=source)

    def _word_pids(self) -> frozenset[int]:
        """PIDs of running ``WINWORD.EXE`` processes. Raises if the list cannot be read."""
        return running_pids(self._run, WORD_PROCESS, "Word")

    def _stop_new_word(self, baseline: frozenset[int]) -> None:
        """Kill Word processes that started after ``baseline`` was taken, and no others."""
        stop_pids(self._run, self._word_pids() - baseline, "Word")
