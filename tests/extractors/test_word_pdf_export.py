"""Word PDF export and the shared conversion path (M8-T13). Word is faked: no process starts."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.common.errors import EncryptedFileError
from docsearch.platform.word_com import (
    CONVERT_SCRIPT,
    WDFORMAT_DOCX,
    WDFORMAT_PDF,
    ConversionError,
    WordConverter,
)

FAKE_PDF = b"%PDF-1.4 fake rendering"


class FakeWord:
    """Stands in for the process runner: records every call and writes the target file."""

    def __init__(
        self,
        returncode: int = 0,
        stderr: bytes = b"",
        output: bytes = FAKE_PDF,
    ) -> None:
        self._returncode = returncode
        self._stderr = stderr
        self._output = output
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(argv))
        if argv[0] == "tasklist":
            return subprocess.CompletedProcess(list(argv), 0, b"", b"")
        if argv[0] == "powershell":
            target = Path(argv[argv.index("-Target") + 1])
            if self._returncode == 0:
                target.write_bytes(self._output)
            return subprocess.CompletedProcess(list(argv), self._returncode, b"", self._stderr)
        return subprocess.CompletedProcess(list(argv), 0, b"", b"")

    def script_call(self) -> list[str]:
        """The argv of the PowerShell conversion call (the only one that is not a listing)."""
        calls = [call for call in self.calls if call[0] == "powershell"]
        assert len(calls) == 1
        return calls[0]


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "letter.docx"
    source.write_bytes(b"synthetic docx bytes")
    return source


def test_pdf_export_passes_format_17_and_absolute_paths(tmp_path: Path) -> None:
    fake = FakeWord()
    source = _source(tmp_path)
    target = tmp_path / "out.pdf"

    WordConverter(run=fake, available=lambda: True).convert_to_pdf(source, target)

    argv = fake.script_call()
    assert argv[argv.index("-Format") + 1] == str(WDFORMAT_PDF) == "17"
    assert argv[argv.index("-Source") + 1] == str(source.absolute())
    assert argv[argv.index("-Target") + 1] == str(target.absolute())
    assert target.read_bytes() == FAKE_PDF


def test_docx_conversion_still_passes_format_16(tmp_path: Path) -> None:
    fake = FakeWord()
    target = tmp_path / "out.docx"

    WordConverter(run=fake, available=lambda: True).convert_to_docx(_source(tmp_path), target)

    argv = fake.script_call()
    assert argv[argv.index("-Format") + 1] == str(WDFORMAT_DOCX) == "16"
    assert target.read_bytes() == FAKE_PDF


def test_pdf_export_opens_read_only_with_macros_disabled() -> None:
    assert "$word.AutomationSecurity = 3" in CONVERT_SCRIPT
    assert "$word.DisplayAlerts = 0" in CONVERT_SCRIPT
    assert "$doc.SaveAs2($Target, [int]$Format)" in CONVERT_SCRIPT
    assert "Open($Source, [ref]$false, [ref]$true, [ref]$false)" in CONVERT_SCRIPT
    assert CONVERT_SCRIPT.isascii()


def test_password_token_maps_to_encrypted_error_and_no_output(tmp_path: Path) -> None:
    fake = FakeWord(returncode=3, stderr=b"DOCSEARCH_PASSWORD")
    target = tmp_path / "out.pdf"

    with pytest.raises(EncryptedFileError):
        WordConverter(run=fake, available=lambda: True).convert_to_pdf(_source(tmp_path), target)

    assert not target.exists()


def test_non_zero_exit_maps_to_conversion_error(tmp_path: Path) -> None:
    fake = FakeWord(returncode=3, stderr=b"DOCSEARCH_CONVERT_FAILED")

    with pytest.raises(ConversionError):
        WordConverter(run=fake, available=lambda: True).convert_to_pdf(
            _source(tmp_path), tmp_path / "out.pdf"
        )


def test_empty_output_maps_to_conversion_error(tmp_path: Path) -> None:
    fake = FakeWord(output=b"")

    with pytest.raises(ConversionError):
        WordConverter(run=fake, available=lambda: True).convert_to_pdf(
            _source(tmp_path), tmp_path / "out.pdf"
        )


def test_missing_output_maps_to_conversion_error(tmp_path: Path) -> None:
    fake = FakeWord()

    def no_output(argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        if argv[0] == "powershell":
            return subprocess.CompletedProcess(list(argv), 0, b"", b"")
        return fake(argv, timeout)

    with pytest.raises(ConversionError):
        WordConverter(run=no_output, available=lambda: True).convert_to_pdf(
            _source(tmp_path), tmp_path / "out.pdf"
        )
