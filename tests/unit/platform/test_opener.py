"""Platform opener: SumatraPDF at a page, default viewer, Explorer select (M2-T11).

Every process start and shell call is a fake; no viewer ever opens.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.platform.opener import (
    SUMATRA_EXE,
    VIEWER_DEFAULT,
    VIEWER_SUMATRA,
    WindowsOpener,
    find_sumatra,
)


class Recorder:
    """Collects what the opener asked the system to do."""

    def __init__(self) -> None:
        self.argv: list[list[str]] = []
        self.started: list[str] = []
        self.commands: list[str] = []

    def run(self, argv: Sequence[str]) -> None:
        self.argv.append(list(argv))

    def start_file(self, path: str) -> None:
        self.started.append(path)

    def start_command(self, command: str) -> None:
        self.commands.append(command)


def _opener(recorder: Recorder, viewer: Path | None) -> WindowsOpener:
    return WindowsOpener(
        run=recorder.run,
        start_file=recorder.start_file,
        find_viewer=lambda: viewer,
        start_command=recorder.start_command,
    )


def test_pdf_opens_in_sumatra_at_the_page(tmp_path: Path) -> None:
    recorder = Recorder()
    viewer = tmp_path / "SumatraPDF.exe"
    pdf = tmp_path / "Hợp đồng thuê nhà.pdf"

    used = _opener(recorder, viewer).open_at_page(pdf, 7)

    assert used == VIEWER_SUMATRA
    assert recorder.argv == [[str(viewer), "-page", "7", str(pdf)]]
    assert recorder.started == []


def test_pdf_without_sumatra_uses_the_default_viewer(tmp_path: Path) -> None:
    recorder = Recorder()
    pdf = tmp_path / "a b.pdf"

    used = _opener(recorder, None).open_at_page(pdf, 3)

    assert used == VIEWER_DEFAULT
    assert recorder.started == [str(pdf)]
    assert recorder.argv == []


def test_word_file_uses_the_default_viewer_even_with_sumatra(tmp_path: Path) -> None:
    recorder = Recorder()
    docx = tmp_path / "Mau.docx"

    used = _opener(recorder, tmp_path / SUMATRA_EXE).open_at_page(docx, 1)

    assert used == VIEWER_DEFAULT
    assert recorder.started == [str(docx)]
    assert recorder.argv == []


def test_pdf_extension_is_case_insensitive(tmp_path: Path) -> None:
    recorder = Recorder()
    viewer = tmp_path / SUMATRA_EXE

    _opener(recorder, viewer).open_at_page(tmp_path / "LOUD.PDF", 2)

    assert recorder.argv == [[str(viewer), "-page", "2", str(tmp_path / "LOUD.PDF")]]


def test_show_in_folder_selects_the_file(tmp_path: Path) -> None:
    recorder = Recorder()
    target = tmp_path / "Tai lieu" / "x.pdf"

    _opener(recorder, None).show_in_folder(target)

    assert recorder.commands == [f'explorer /select,"{target}"']
    assert recorder.argv == []


def test_find_sumatra_prefers_path(tmp_path: Path) -> None:
    on_path = str(tmp_path / SUMATRA_EXE)

    found = find_sumatra(environ={}, which=lambda name: on_path if name == "SumatraPDF" else None)

    assert found == Path(on_path)


def test_find_sumatra_looks_in_program_files(tmp_path: Path) -> None:
    install = tmp_path / "Program Files" / "SumatraPDF"
    install.mkdir(parents=True)
    exe = install / SUMATRA_EXE
    exe.write_bytes(b"MZ")

    found = find_sumatra(
        environ={"ProgramFiles": str(tmp_path / "Program Files")}, which=lambda _: None
    )

    assert found == exe


def _install_sumatra(base: Path) -> Path:
    """Put a fake SumatraPDF.exe in ``base\\SumatraPDF`` and return the exe path."""
    install = base / "SumatraPDF"
    install.mkdir(parents=True)
    exe = install / SUMATRA_EXE
    exe.write_bytes(b"")
    return exe


def _no_path(_: str) -> None:
    return None


def test_find_sumatra_looks_in_local_app_data(tmp_path: Path) -> None:
    exe = _install_sumatra(tmp_path / "Local")

    found = find_sumatra(environ={"LOCALAPPDATA": str(tmp_path / "Local")}, which=_no_path)

    assert found == exe


def test_find_sumatra_prefers_local_app_data_over_program_files(tmp_path: Path) -> None:
    local_exe = _install_sumatra(tmp_path / "Local")
    _install_sumatra(tmp_path / "Program Files")

    found = find_sumatra(
        environ={
            "LOCALAPPDATA": str(tmp_path / "Local"),
            "ProgramFiles": str(tmp_path / "Program Files"),
        },
        which=_no_path,
    )

    assert found == local_exe


def test_find_sumatra_looks_in_program_files_x86(tmp_path: Path) -> None:
    exe = _install_sumatra(tmp_path / "Program Files (x86)")

    found = find_sumatra(
        environ={"ProgramFiles(x86)": str(tmp_path / "Program Files (x86)")}, which=_no_path
    )

    assert found == exe


def test_find_sumatra_skips_a_folder_without_the_exe(tmp_path: Path) -> None:
    (tmp_path / "Local" / "SumatraPDF").mkdir(parents=True)
    program_exe = _install_sumatra(tmp_path / "Program Files")

    found = find_sumatra(
        environ={
            "LOCALAPPDATA": str(tmp_path / "Local"),
            "ProgramFiles": str(tmp_path / "Program Files"),
        },
        which=_no_path,
    )

    assert found == program_exe


def test_find_sumatra_returns_none_when_absent(tmp_path: Path) -> None:
    environ = {
        "LOCALAPPDATA": str(tmp_path / "Local"),
        "ProgramFiles": str(tmp_path / "Program Files"),
        "ProgramFiles(x86)": str(tmp_path / "Program Files (x86)"),
    }
    for folder in environ.values():
        Path(folder).mkdir(parents=True)

    found = find_sumatra(environ=environ, which=_no_path)

    assert found is None
