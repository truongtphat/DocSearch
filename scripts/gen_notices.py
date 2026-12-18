"""Write THIRD_PARTY_NOTICES.md from the installed packages (M6-T09). Standard library only.

The versions come from the installed distributions (``importlib.metadata``), so the file
matches the build it describes. ``--texts-out DIR`` also copies the licence files that the
installed packages ship, next to the full texts in ``licenses/``.

Usage (from the project root, with the venv or any Python 3.12):
    python scripts/gen_notices.py --out THIRD_PARTY_NOTICES.md [--texts-out DIR]
        [--tesseract-exe PATH] [--sumatra-version VERSION] [--sevenzip-version VERSION]
        [--repo-url URL]

Exit codes: 0 written; 1 a required package, the Tesseract program, the SumatraPDF version or
the 7-Zip version is missing.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

LICENCE_PREFIXES = ("LICENSE", "LICENCE", "COPYING")
EXIT_OK = 0
EXIT_MISSING = 1


@dataclass(frozen=True)
class Component:
    """One third-party component shipped with DocSearch.

    ``dist`` is the installed distribution name (``None`` for Tesseract, which is a program
    and not a Python package). ``text`` is the file name of the full licence text in
    ``licenses/``, or ``None`` when the package metadata holds the text.
    """

    name: str
    dist: str | None
    licence: str
    home: str
    text: str | None


PYTHON_COMPONENTS: tuple[Component, ...] = (
    Component("PyMuPDF", "pymupdf", "AGPL-3.0", "https://pymupdf.readthedocs.io", "AGPL-3.0.txt"),
    Component(
        "PySide6 (Qt for Python)",
        "PySide6",
        "LGPL-3.0-only (Qt is used under the LGPL; GPL also offered by Qt)",
        "https://doc.qt.io/qtforpython-6/",
        "LGPL-3.0.txt",
    ),
    Component("Typer", "typer", "MIT", "https://typer.tiangolo.com", None),
    Component("RapidFuzz", "rapidfuzz", "MIT", "https://github.com/rapidfuzz/RapidFuzz", None),
    Component("NumPy", "numpy", "BSD-3-Clause", "https://numpy.org", None),
    Component("Pillow", "pillow", "MIT-CMU (HPND)", "https://python-pillow.org", None),
    Component(
        "openpyxl",
        "openpyxl",
        "MIT",
        "https://foss.heptapod.net/openpyxl/openpyxl",
        None,
    ),
    Component(
        "watchdog",
        "watchdog",
        "Apache-2.0",
        "https://github.com/gorakhargosh/watchdog",
        "APACHE-2.0.txt",
    ),
    Component(
        "PyInstaller (packager and bootloader)",
        "pyinstaller",
        "GPL-2.0-or-later with the bootloader exception",
        "https://pyinstaller.org",
        None,
    ),
)

TESSERACT = Component(
    "Tesseract OCR",
    None,
    "Apache-2.0",
    "https://github.com/tesseract-ocr/tesseract",
    "APACHE-2.0.txt",
)
TESSDATA = Component(
    "Tesseract language data (tessdata_fast: vie, eng, osd)",
    None,
    "Apache-2.0",
    "https://github.com/tesseract-ocr/tessdata_fast",
    "APACHE-2.0.txt",
)
# 7-Zip is used unchanged as a separate program (D-073) to extract .7z and .rar archives.
SEVENZIP = Component(
    "7-Zip (7z.exe and 7z.dll, used to extract .7z and .rar archives)",
    None,
    "LGPL-2.1-or-later with the unRAR licence restriction; some parts BSD-3-Clause",
    "https://www.7-zip.org",
    "7-Zip-License.txt",
)
# SumatraPDF's installer is offered by the setup (D-072); it is not part of the app folder.
SUMATRA = Component(
    "SumatraPDF (offered by the setup, installed separately with the user's approval, "
    "not modified)",
    None,
    "GPL-3.0",
    "https://www.sumatrapdfreader.org",
    "GPL-3.0.txt",
)
# The UI and numbers fonts (M14-T01, D-103): static font files, not Python packages. Their full
# texts are in licenses/ (copied by scripts/build.ps1 with the other licence texts).
BE_VIETNAM_PRO = Component(
    "Be Vietnam Pro",
    None,
    "OFL-1.1",
    "https://github.com/bettergui/BeVietnamPro",
    "OFL-BeVietnamPro.txt",
)
INTER = Component("Inter", None, "OFL-1.1", "https://github.com/rsms/inter", "OFL-Inter.txt")
FONTS: tuple[Component, ...] = (BE_VIETNAM_PRO, INTER)
FONT_VERSION = "static 400, 500, 600"


def installed_version(dist: str) -> str:
    """The installed version of ``dist``; raises ``metadata.PackageNotFoundError`` if absent."""
    return metadata.version(dist)


def tesseract_version(exe: Path) -> str:
    """The first word-pair of ``tesseract --version``, for example ``tesseract 5.5.0``."""
    completed = subprocess.run(
        [str(exe), "--version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    first_line = (completed.stdout or completed.stderr).splitlines()[0].strip()
    return first_line


def render_notices(
    rows: Sequence[tuple[Component, str]],
    *,
    repo_url: str,
) -> str:
    """The Markdown text of the notices for ``(component, version)`` rows."""
    lines = [
        "# Third-party notices",
        "",
        "DocSearch's own source code is MIT-licensed (see `LICENSE`). The packaged program",
        "also contains the components below, each under its own licence. The PyMuPDF component",
        "is AGPL-3.0, so the packaged program is distributed under the terms of the AGPL-3.0.",
        "This file is generated by `scripts/gen_notices.py` from the installed versions.",
        "",
        "| Component | Version | Licence | Home page | Full text |",
        "| --- | --- | --- | --- | --- |",
    ]
    for component, version in rows:
        text = f"`licenses/{component.text}`" if component.text else "in the package"
        lines.append(
            f"| {component.name} | {version} | {component.licence} | {component.home} | {text} |"
        )
    lines += [
        "",
        "## Source availability",
        "",
        "PyMuPDF (AGPL-3.0) and PySide6 (LGPL-3.0) are used unchanged. Their source code is",
        "available from the home pages above. DocSearch's source code, which is the complete",
        "corresponding source of the program, is published in the project's public repository"
        f"{_location(repo_url)}.",
        "",
        "Tesseract and the language data are Apache-2.0 and are used unchanged. The Apache-2.0",
        "text is in `licenses/APACHE-2.0.txt`.",
        "",
        "SumatraPDF is GPL-3.0. The setup carries its unmodified official installer and runs it",
        "only when the user approves; it is a separate program, not part of DocSearch. The GPL-3.0",
        "text is in `licenses/GPL-3.0.txt`; its source code is available from its home page.",
        "",
        "7-Zip is used unchanged as a separate program. Its licence, including the unRAR",
        "restriction (the RAR code may not be used to create RAR archives), is in",
        "`licenses/7-Zip-License.txt`; source code is available from its home page.",
        "",
        "Be Vietnam Pro and Inter are used unchanged under the SIL Open Font License 1.1. Their",
        "licence texts are in `licenses/OFL-BeVietnamPro.txt` and `licenses/OFL-Inter.txt`.",
        "",
    ]
    return "\n".join(lines)


def _location(repo_url: str) -> str:
    return f" at {repo_url}" if repo_url else ""


def _licence_files(dist: str) -> list[Path]:
    """Licence files the installed distribution ships in its metadata folder."""
    package = metadata.distribution(dist)
    found: list[Path] = []
    for item in package.files or []:
        if "dist-info" in item.parts and item.name.upper().startswith(LICENCE_PREFIXES):
            found.append(Path(str(package.locate_file(item))))
    return found


def copy_licence_texts(dist: str, out_dir: Path) -> list[Path]:
    """Copy the licence files of ``dist`` into ``out_dir`` as ``<dist>-<file name>``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for source in _licence_files(dist):
        target = out_dir / f"{dist}-{source.name}"
        shutil.copyfile(source, target)
        copied.append(target)
    return copied


def _rows(
    tesseract_exe: Path | None,
    sumatra_version: str | None = None,
    sevenzip_version: str | None = None,
) -> tuple[list[tuple[Component, str]], list[str]]:
    rows: list[tuple[Component, str]] = []
    missing: list[str] = []
    for component in PYTHON_COMPONENTS:
        if component.dist is None:  # pragma: no cover - every Python component has a dist
            continue
        try:
            rows.append((component, installed_version(component.dist)))
        except metadata.PackageNotFoundError:
            missing.append(component.dist)
    if tesseract_exe is None or not tesseract_exe.is_file():
        missing.append("tesseract")
    else:
        rows.append((TESSERACT, tesseract_version(tesseract_exe)))
        rows.append((TESSDATA, "tessdata_fast"))
    if sevenzip_version:
        rows.append((SEVENZIP, sevenzip_version))
    else:
        missing.append("7-zip")
    if sumatra_version:
        rows.append((SUMATRA, sumatra_version))
    else:
        missing.append("sumatrapdf")
    return rows, missing


def font_rows() -> list[tuple[Component, str]]:
    """The rows of the bundled fonts; they have no installed version to read."""
    return [(component, FONT_VERSION) for component in FONTS]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Write THIRD_PARTY_NOTICES.md.")
    parser.add_argument("--out", type=Path, required=True, help="Markdown file to write")
    parser.add_argument("--texts-out", type=Path, help="copy shipped licence files here")
    parser.add_argument("--tesseract-exe", type=Path, help="tesseract.exe (for its version)")
    parser.add_argument(
        "--sumatra-version", default=None, help="SumatraPDF version (from its installer)"
    )
    parser.add_argument("--sevenzip-version", default=None, help="7-Zip version (from its 7z.exe)")
    parser.add_argument("--repo-url", default="", help="public repository URL to name")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rows, missing = _rows(args.tesseract_exe, args.sumatra_version, args.sevenzip_version)
    if missing:
        sys.stderr.write(f"missing for the notices: {', '.join(missing)}\n")
        return EXIT_MISSING
    rows.extend(font_rows())
    args.out.write_text(render_notices(rows, repo_url=args.repo_url), encoding="utf-8")
    if args.texts_out is not None:
        for component, _version in rows:
            if component.dist is not None:
                copy_licence_texts(component.dist, args.texts_out)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
