"""LibreOffice converter with a fake process runner: no ``soffice`` is started (M4-T03).

The fake keeps a small process table. ``tasklist`` answers from it, ``taskkill`` removes nothing
(it only records the PIDs), and the fake ``soffice`` call adds the processes it "starts". Tests
check the command line, the profile folder, the timeout, which processes may be stopped, the
error mapping, the source file and the program search order. LibreOffice is not installed on
the dev PC, so nothing here runs the real program.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from docsearch.platform.libreoffice import LibreOfficeConverter, locate_soffice
from docsearch.platform.office_convert import ConversionError

TIMEOUT = 5.0
PROGRAM = Path("C:/fake/LibreOffice/program/soffice.exe")
OUTPUT_BYTES = b"PK fake docx"
USER_SOFFICE_BIN = 200  # a LibreOffice window the user already has open
NEW_SOFFICE_EXE = 501
NEW_SOFFICE_BIN = 500


def _completed(
    returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def _rows(image: str, pids: Sequence[int]) -> bytes:
    return "".join(f'"{image}","{pid}","Console","1","50,000 K"\r\n' for pid in pids).encode()


class FakeOffice:
    """Fake ``tasklist``, ``taskkill`` and ``soffice``. ``mode`` picks how soffice ends."""

    def __init__(
        self,
        *,
        mode: str = "ok",
        running: Mapping[str, Sequence[int]] | None = None,
        new_pids: Sequence[tuple[str, int]] = (),
        broken_listing: bool = False,
    ) -> None:
        self.mode = mode
        self.table: dict[str, list[int]] = {"soffice.exe": [], "soffice.bin": []}
        for image, pids in (running or {}).items():
            self.table[image] = list(pids)
        self._new_pids = list(new_pids)
        self._broken_listing = broken_listing
        self.calls: list[list[str]] = []
        self.killed: list[int] = []
        self.profile_existed: list[bool] = []

    def __call__(self, argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(argv))
        if argv[0] == "tasklist":
            return self._tasklist(argv)
        if argv[0] == "taskkill":
            self.killed.append(int(argv[2]))
            return _completed()
        return self._soffice(argv, timeout)

    def _tasklist(self, argv: Sequence[str]) -> subprocess.CompletedProcess[bytes]:
        if self._broken_listing:
            return _completed(returncode=1)
        image = argv[argv.index("/FI") + 1].removeprefix("IMAGENAME eq ")
        return _completed(stdout=_rows(image, self.table.get(image, [])))

    def _soffice(self, argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        outdir = Path(argv[argv.index("--outdir") + 1])
        self.profile_existed.append((outdir.parent / "profile").is_dir())
        for image, pid in self._new_pids:
            self.table.setdefault(image, []).append(pid)
        if self.mode == "timeout":
            raise subprocess.TimeoutExpired(cmd=str(argv[0]), timeout=timeout)
        if self.mode == "ok":
            (outdir / "input.docx").write_bytes(OUTPUT_BYTES)
            return _completed()
        if self.mode == "fail":
            return _completed(returncode=1, stderr=b"some text the user must not see")
        return _completed()  # "silent": exit 0 and no output file


def _source(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "Báo cáo mẫu.doc"
    source.write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 60)
    return source


def _converter(fake: FakeOffice, *, installed: bool = True) -> LibreOfficeConverter:
    return LibreOfficeConverter(
        run=fake, timeout=TIMEOUT, locate=lambda: PROGRAM if installed else None
    )


def _target(tmp_path: Path, name: str = "converted.docx") -> Path:
    folder = tmp_path / "dst"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def _outdir_of(argv: Sequence[str]) -> Path:
    return Path(argv[argv.index("--outdir") + 1])


# --- locating soffice ------------------------------------------------------------------------


def test_locate_prefers_path_then_program_files(tmp_path: Path) -> None:
    on_path = tmp_path / "bin" / "soffice.exe"
    pf_exe = tmp_path / "pf" / "LibreOffice" / "program" / "soffice.exe"
    x86_exe = tmp_path / "x86" / "LibreOffice" / "program" / "soffice.exe"
    for exe in (on_path, pf_exe, x86_exe):
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"MZ")
    environ = {"ProgramFiles": str(tmp_path / "pf"), "ProgramFiles(x86)": str(tmp_path / "x86")}

    assert locate_soffice(environ, which=lambda name: str(on_path)) == on_path
    assert locate_soffice(environ, which=lambda name: None) == pf_exe
    assert locate_soffice({"ProgramFiles(x86)": str(tmp_path / "x86")}, lambda name: None) == (
        x86_exe
    )
    assert locate_soffice(environ, which=lambda name: str(tmp_path / "missing.exe")) == pf_exe
    assert locate_soffice({}, which=lambda name: None) is None


def test_is_available_follows_locate() -> None:
    fake = FakeOffice()

    assert LibreOfficeConverter(run=fake, locate=lambda: None).is_available() is False
    assert LibreOfficeConverter(run=fake, locate=lambda: PROGRAM).is_available() is True


# --- command line and profile ----------------------------------------------------------------


def test_command_line_has_profile_headless_and_convert_filter(tmp_path: Path) -> None:
    fake = FakeOffice()
    source = _source(tmp_path / "src")

    _converter(fake).convert_to_docx(source, _target(tmp_path))

    argv = fake.calls[-1]
    assert argv[0] == str(PROGRAM)
    assert argv[1].startswith("-env:UserInstallation=file:///")
    for flag in ("--headless", "--norestore", "--nolockcheck", "--outdir"):
        assert flag in argv
    assert argv[argv.index("--convert-to") + 1] == "docx:MS Word 2007 XML"


def test_profile_is_unique_per_call_and_removed(tmp_path: Path) -> None:
    fake = FakeOffice()
    converter = _converter(fake)
    source = _source(tmp_path / "src")

    converter.convert_to_docx(source, _target(tmp_path, "one.docx"))
    converter.convert_to_docx(source, _target(tmp_path, "two.docx"))

    profiles = [call[1] for call in fake.calls if call[1].startswith("-env:UserInstallation=")]
    assert len(profiles) == 2
    assert profiles[0] != profiles[1]
    assert fake.profile_existed == [True, True]
    assert all(profile.startswith("-env:UserInstallation=file:///") for profile in profiles)
    assert not any(
        (Path(call[call.index("--outdir") + 1]).parent / "profile").exists()
        for call in fake.calls
        if "--outdir" in call
    )


def test_no_shell_and_paths_are_arguments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        if argv[0] == "tasklist":
            return _completed()
        captured["argv"] = argv
        captured.update(kwargs)
        _outdir_of(argv).joinpath("input.docx").write_bytes(OUTPUT_BYTES)
        return _completed()

    monkeypatch.setattr(subprocess, "run", fake_run)
    source = _source(tmp_path / "src")
    target = _target(tmp_path)

    LibreOfficeConverter(timeout=TIMEOUT, locate=lambda: PROGRAM).convert_to_docx(source, target)

    argv = captured["argv"]
    assert isinstance(argv, list)
    assert argv[0] == str(PROGRAM)
    assert captured["shell"] is False
    assert captured["timeout"] == TIMEOUT
    assert target.read_bytes() == OUTPUT_BYTES


# --- results and errors ----------------------------------------------------------------------


def test_success_writes_target_and_stops_nothing(tmp_path: Path) -> None:
    fake = FakeOffice(running={"soffice.bin": [USER_SOFFICE_BIN]})
    target = _target(tmp_path)

    _converter(fake).convert_to_docx(_source(tmp_path / "src"), target)

    assert target.read_bytes() == OUTPUT_BYTES
    assert fake.killed == []


def test_source_folder_is_not_written_to(tmp_path: Path) -> None:
    fake = FakeOffice()
    source = _source(tmp_path / "src")
    before_names = sorted(path.name for path in source.parent.iterdir())
    before_bytes = source.read_bytes()

    _converter(fake).convert_to_docx(source, _target(tmp_path))

    assert sorted(path.name for path in source.parent.iterdir()) == before_names
    assert source.read_bytes() == before_bytes
    assert Path(fake.calls[-1][-1]) != source


def test_timeout_kills_only_new_office_processes(tmp_path: Path) -> None:
    fake = FakeOffice(
        mode="timeout",
        running={"soffice.exe": [], "soffice.bin": [USER_SOFFICE_BIN]},
        new_pids=[("soffice.bin", NEW_SOFFICE_BIN), ("soffice.exe", NEW_SOFFICE_EXE)],
    )
    target = _target(tmp_path)

    with pytest.raises(ConversionError):
        _converter(fake).convert_to_docx(_source(tmp_path / "src"), target)

    assert sorted(fake.killed) == [NEW_SOFFICE_BIN, NEW_SOFFICE_EXE]
    assert USER_SOFFICE_BIN not in fake.killed
    assert not target.exists()


def test_failed_conversion_kills_only_new_processes(tmp_path: Path) -> None:
    fake = FakeOffice(
        mode="fail",
        running={"soffice.bin": [USER_SOFFICE_BIN]},
        new_pids=[("soffice.bin", NEW_SOFFICE_BIN)],
    )

    with pytest.raises(ConversionError) as info:
        _converter(fake).convert_to_docx(_source(tmp_path / "src"), _target(tmp_path, "a.docx"))

    assert fake.killed == [NEW_SOFFICE_BIN]
    assert "some text" not in str(info.value)


def test_exit_zero_without_output_is_a_conversion_error(tmp_path: Path) -> None:
    fake = FakeOffice(mode="silent")
    target = _target(tmp_path)

    with pytest.raises(ConversionError):
        _converter(fake).convert_to_docx(_source(tmp_path / "src"), target)

    assert not target.exists()


def test_missing_program_runs_nothing(tmp_path: Path) -> None:
    fake = FakeOffice()

    with pytest.raises(ConversionError):
        _converter(fake, installed=False).convert_to_docx(
            _source(tmp_path / "src"), _target(tmp_path, "a.docx")
        )

    assert fake.calls == []


def test_failed_process_listing_starts_nothing(tmp_path: Path) -> None:
    fake = FakeOffice(broken_listing=True)

    with pytest.raises(ConversionError):
        _converter(fake).convert_to_docx(_source(tmp_path / "src"), _target(tmp_path, "a.docx"))

    assert [call[0] for call in fake.calls] == ["tasklist"]
