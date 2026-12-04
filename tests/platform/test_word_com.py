"""Word COM converter with a fake process runner: no Word is started (M4-T02).

The runner records every program the converter asks for. Tests check the command lines, the
timeout, the Word processes that may be stopped, the error mapping and the temporary folder.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.common.errors import EncryptedFileError
from docsearch.platform import word_com
from docsearch.platform.word_com import ConversionError, WordConverter, parse_pids

TIMEOUT = 5.0
SOURCE_NAME = "Hợp đồng mẫu.doc"
TARGET_NAME = "converted.docx"


def _completed(
    returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def _tasklist(*pids: int) -> bytes:
    """Output of ``tasklist /FO CSV /NH`` for the given WINWORD PIDs."""
    return "".join(f'"WINWORD.EXE","{pid}","Console","1","50,000 K"\r\n' for pid in pids).encode()


class FakeRunner:
    """Scripted runner: ``tasklist`` answers from a queue, PowerShell answers once."""

    def __init__(
        self,
        *,
        listings: Sequence[bytes] = (),
        ps_result: subprocess.CompletedProcess[bytes] | None = None,
        ps_error: BaseException | None = None,
        write_output: bool = True,
    ) -> None:
        self.calls: list[list[str]] = []
        self.timeouts: list[tuple[str, float]] = []
        self._listings = list(listings)
        self._ps_result = ps_result if ps_result is not None else _completed()
        self._ps_error = ps_error
        self._write_output = write_output

    def __call__(self, argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(argv))
        program = argv[0]
        self.timeouts.append((program, timeout))
        if program == "tasklist":
            return _completed(stdout=self._listings.pop(0) if self._listings else b"")
        if program == "taskkill":
            return _completed()
        if self._ps_error is not None:
            raise self._ps_error
        if self._ps_result.returncode == 0 and self._write_output:
            _target_of(argv).write_bytes(b"PK fake docx")
        return self._ps_result

    def taskkill_pids(self) -> list[str]:
        return [call[2] for call in self.calls if call[0] == "taskkill"]

    def script_paths(self) -> list[Path]:
        return [Path(call[call.index("-File") + 1]) for call in self.calls if "-File" in call]


def _target_of(argv: Sequence[str]) -> Path:
    return Path(argv[argv.index("-Target") + 1])


def _paths(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / SOURCE_NAME
    source.write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 60)
    return source, tmp_path / TARGET_NAME


def _converter(runner: FakeRunner, *, available: bool = True) -> WordConverter:
    return WordConverter(run=runner, timeout=TIMEOUT, available=lambda: available)


def test_is_available_follows_registry_probe() -> None:
    assert _converter(FakeRunner(), available=True).is_available() is True
    assert _converter(FakeRunner(), available=False).is_available() is False


def test_command_line_has_no_shell_and_uses_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, object] = {}

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        captured["argv"] = argv
        captured.update(kwargs)
        return _completed()

    monkeypatch.setattr(word_com.subprocess, "run", fake_run)

    word_com._run(["powershell", "-File", "x.ps1"], TIMEOUT)

    assert captured["shell"] is False
    assert captured["timeout"] == TIMEOUT
    assert captured["capture_output"] is True
    assert captured["argv"] == ["powershell", "-File", "x.ps1"]


def test_conversion_passes_paths_as_separate_arguments(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(listings=[_tasklist(), _tasklist()])

    _converter(runner).convert_to_docx(source, target)

    powershell = [call for call in runner.calls if call[0] == "powershell"]
    assert len(powershell) == 1
    argv = powershell[0]
    assert argv[argv.index("-Source") + 1] == str(source.absolute())
    assert argv[argv.index("-Target") + 1] == str(target.absolute())
    assert "-NonInteractive" in argv and "-NoProfile" in argv
    assert ("powershell", TIMEOUT) in runner.timeouts


def test_success_writes_target_and_stops_no_word(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(listings=[_tasklist(100), _tasklist(100)])

    _converter(runner).convert_to_docx(source, target)

    assert target.read_bytes() == b"PK fake docx"
    assert runner.taskkill_pids() == []


def test_timeout_kills_new_word_only(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(
        listings=[_tasklist(100, 200), _tasklist(100, 200, 300, 400)],
        ps_error=subprocess.TimeoutExpired(cmd="powershell", timeout=TIMEOUT),
    )

    with pytest.raises(ConversionError):
        _converter(runner).convert_to_docx(source, target)

    assert runner.taskkill_pids() == ["300", "400"]
    assert "100" not in runner.taskkill_pids() and "200" not in runner.taskkill_pids()
    assert not target.exists()


def test_password_error_maps_to_encrypted(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(
        listings=[_tasklist(), _tasklist()],
        ps_result=_completed(returncode=3, stderr=b"DOCSEARCH_PASSWORD"),
    )

    with pytest.raises(EncryptedFileError) as info:
        _converter(runner).convert_to_docx(source, target)

    assert info.value.path == source


def test_other_failure_maps_to_conversion_error_without_text(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(
        listings=[_tasklist(), _tasklist()],
        ps_result=_completed(returncode=3, stderr=b"DOCSEARCH_CONVERT_FAILED"),
    )

    with pytest.raises(ConversionError) as info:
        _converter(runner).convert_to_docx(source, target)

    assert "secret" not in str(info.value).casefold()
    assert not isinstance(info.value, EncryptedFileError)


def test_temp_folder_removed_on_error(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(
        listings=[_tasklist(), _tasklist()],
        ps_result=_completed(returncode=1),
    )

    with pytest.raises(ConversionError):
        _converter(runner).convert_to_docx(source, target)

    scripts = runner.script_paths()
    assert len(scripts) == 1
    assert not scripts[0].exists()
    assert not scripts[0].parent.exists()


def test_exit_zero_without_output_is_a_conversion_error(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    runner = FakeRunner(listings=[_tasklist(), _tasklist()], write_output=False)

    with pytest.raises(ConversionError):
        _converter(runner).convert_to_docx(source, target)

    assert not target.exists()


def test_failed_listing_starts_nothing(tmp_path: Path) -> None:
    source, target = _paths(tmp_path)
    calls: list[str] = []

    def broken(argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv[0])
        return _completed(returncode=1)

    with pytest.raises(ConversionError):
        WordConverter(run=broken, timeout=TIMEOUT, available=lambda: True).convert_to_docx(
            source, target
        )

    assert calls == ["tasklist"]


def test_parse_pids_reads_only_winword_rows() -> None:
    listing = (
        b'"Image Name","PID","Session Name","Session#","Mem Usage"\r\n'
        b'"WINWORD.EXE","4312","Console","1","90,000 K"\r\n'
        b'"notepad.exe","999","Console","1","1,000 K"\r\n'
        b'"winword.exe","77","Console","1","1,000 K"\r\n'
    )

    assert parse_pids(listing) == frozenset({4312, 77})
    assert parse_pids(b"INFO: No tasks are running which match the specified criteria.\r\n") == (
        frozenset()
    )
