# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: one folder with the desktop program DocSearch.exe and the CLI docsearch-cli.exe.

Run by scripts/build.ps1 (M6-T09). The script sets three environment variables:
DOCSEARCH_TESSDATA_MODEL (fast or best), DOCSEARCH_TESSDATA_DIR (the folder with the chosen
model's language files), DOCSEARCH_TESSERACT_DIR (Tesseract's program folder) and
DOCSEARCH_SEVENZIP_DIR (the 64-bit 7-Zip folder with 7z.exe and 7z.dll). Settings shared with the
tests live in build/build_config.py.
"""

import os
import sys
from pathlib import Path

SPEC_DIR = Path(SPECPATH).resolve()  # noqa: F821 - SPECPATH is set by PyInstaller
sys.path.insert(0, str(SPEC_DIR))
import build_config as cfg  # noqa: E402

ROOT = SPEC_DIR.parent
SRC = ROOT / cfg.SOURCE_DIR
ICON = str(ROOT / cfg.ICON_FILE)
if not Path(ICON).is_file():
    raise SystemExit(
        f"icon file is missing: {ICON}; run scripts/make_app_icon.py; scripts/build.ps1 does"
    )


def _env_folder(name: str) -> Path:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"{name} must be set; scripts/build.ps1 sets it")
    folder = Path(value)
    if not folder.is_dir():
        raise SystemExit(f"{name} is not a folder: {folder}")
    return folder


def _model() -> str:
    model = os.environ.get("DOCSEARCH_TESSDATA_MODEL", cfg.DEFAULT_TESSDATA_MODEL).strip()
    if model not in cfg.TESSDATA_MODELS:
        raise SystemExit(f"DOCSEARCH_TESSDATA_MODEL must be one of {cfg.TESSDATA_MODELS}")
    return model


def _required_file(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"required file is missing: {path}")
    return str(path)


def _imported_dlls(exe: Path) -> set[str]:
    """Lower-case DLL names that a Windows program imports directly (its import table)."""
    import pefile  # shipped with PyInstaller; read-only use of the file

    pe = pefile.PE(str(exe), fast_load=True)
    try:
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]]
        )
        entries = getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])
        return {entry.dll.decode("ascii", errors="ignore").lower() for entry in entries}
    finally:
        pe.close()


def _tesseract_dlls(tesseract: Path) -> list[Path]:
    """The DLLs of the Tesseract folder that tesseract.exe needs, found transitively.

    The folder also holds the training tools' dependencies (Pango, Cairo, ICU and so on) that the
    OCR program does not load; copying only the import closure keeps the bundle small.
    """
    available = {path.name.lower(): path for path in tesseract.glob("*.dll")}
    needed: dict[str, Path] = {}
    pending = sorted(_imported_dlls(tesseract / "tesseract.exe"))
    while pending:
        name = pending.pop()
        if name in needed or name not in available:
            continue
        needed[name] = available[name]
        pending.extend(_imported_dlls(available[name]))
    return sorted(needed.values())


def _agent_datas() -> list[tuple[str, str]]:
    """Every agent command file under AGENTS_SOURCE, in the same sub-folder of the bundle."""
    source = ROOT / cfg.AGENTS_SOURCE
    items: list[tuple[str, str]] = []
    for md_file in sorted(source.rglob("*.md")):
        folder = md_file.parent.relative_to(source).as_posix()
        target = cfg.AGENTS_TARGET if folder == "." else f"{cfg.AGENTS_TARGET}/{folder}"
        items.append((str(md_file), target))
    return items


def _datas() -> list[tuple[str, str]]:
    """Resource files as (source, folder inside the bundle) pairs."""
    model = _model()
    tessdata = _env_folder("DOCSEARCH_TESSDATA_DIR")
    tesseract = _env_folder("DOCSEARCH_TESSERACT_DIR")
    sevenzip = _env_folder("DOCSEARCH_SEVENZIP_DIR")
    items: list[tuple[str, str]] = []
    for name in cfg.SEVENZIP_FILES:
        items.append((_required_file(sevenzip / name), cfg.SEVENZIP_TARGET))
    for name in cfg.TESSDATA_FILES:
        items.append((_required_file(tessdata / name), f"{cfg.TESSDATA_TARGET}/{model}"))
    items.append((_required_file(tesseract / "tesseract.exe"), cfg.TESSERACT_TARGET))
    for dll in _tesseract_dlls(tesseract):
        items.append((str(dll), cfg.TESSERACT_TARGET))
    for toml in sorted((ROOT / cfg.I18N_SOURCE).glob("*.toml")):
        items.append((str(toml), cfg.I18N_TARGET))
    for sql in sorted((ROOT / cfg.MIGRATIONS_SOURCE).glob("*.sql")):
        items.append((str(sql), cfg.MIGRATIONS_TARGET))
    for guide in sorted((ROOT / cfg.GUIDE_SOURCE).glob("user-guide*.md")):
        items.append((str(guide), cfg.GUIDE_TARGET))
    for picture in sorted((ROOT / cfg.GUIDE_IMAGE_SOURCE).glob("guide-*.png")):
        items.append((str(picture), cfg.GUIDE_IMAGE_TARGET))
    for picture in sorted((ROOT / cfg.ICON_SOURCE).glob("*.png")):
        items.append((str(picture), cfg.ICON_TARGET))
    for font in sorted((ROOT / cfg.FONT_SOURCE).glob("*")):
        if font.is_file():
            items.append((str(font), cfg.FONT_TARGET))
    items.extend(_agent_datas())
    return items


DATAS = _datas()
EXCLUDES = list(cfg.EXCLUDED_MODULES)

# The CLI is analysed too; MERGE moves the modules both programs share into the first analysis.
gui_analysis = Analysis(  # noqa: F821 - provided by PyInstaller
    [str(ROOT / cfg.GUI_ENTRY)],
    pathex=[str(SRC)],
    binaries=[],
    datas=DATAS,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
cli_analysis = Analysis(  # noqa: F821
    [str(ROOT / cfg.CLI_ENTRY)],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
MERGE(  # noqa: F821
    (gui_analysis, cfg.APP_NAME, cfg.APP_NAME),
    (cli_analysis, cfg.CLI_NAME, cfg.CLI_NAME),
)
# Hooks collect data of the excluded extras too; drop those files from the bundle.
for _analysis in (gui_analysis, cli_analysis):
    _analysis.datas = [
        entry
        for entry in _analysis.datas
        if not str(entry[0]).replace("\\", "/").startswith(cfg.EXCLUDED_DATA_PREFIXES)
    ]

gui_pyz = PYZ(gui_analysis.pure)  # noqa: F821
cli_pyz = PYZ(cli_analysis.pure)  # noqa: F821

gui_exe = EXE(  # noqa: F821
    gui_pyz,
    gui_analysis.scripts,
    [],
    exclude_binaries=True,
    name=cfg.APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # the desktop program has no console window
    icon=ICON,
)
cli_exe = EXE(  # noqa: F821
    cli_pyz,
    cli_analysis.scripts,
    [],
    exclude_binaries=True,
    name=cfg.CLI_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=ICON,
)
coll = COLLECT(  # noqa: F821
    gui_exe,
    gui_analysis.binaries,
    gui_analysis.datas,
    cli_exe,
    cli_analysis.binaries,
    cli_analysis.datas,
    strip=False,
    upx=False,
    name=cfg.APP_NAME,
)
