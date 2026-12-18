"""Packaging settings of the PyInstaller build (M6-T09). Plain data: no PyInstaller import.

Read by ``build/docsearch.spec`` and by ``tests/test_build_config.py``. ``scripts/build.ps1``
runs the build and copies the licence files next to the programs.
"""

from __future__ import annotations

APP_NAME = "DocSearch"  # folder dist/DocSearch and the GUI program DocSearch.exe
# Not "docsearch": Windows file names are case-blind and would clash with DocSearch.exe.
CLI_NAME = "docsearch-cli"  # the console program docsearch-cli.exe
GUI_ENTRY = "build/entry_gui.py"
CLI_ENTRY = "build/entry_cli.py"
SOURCE_DIR = "src"
# Resource folder inside the bundle: common/paths.py resource_dir() returns <bundle>/docsearch.
RESOURCE_PACKAGE = "docsearch"
I18N_SOURCE = "src/docsearch/gui/i18n"
I18N_TARGET = f"{RESOURCE_PACKAGE}/gui/i18n"
# Schema migrations are read from index/migrations next to the index module (migrate.py).
MIGRATIONS_SOURCE = "src/docsearch/index/migrations"
MIGRATIONS_TARGET = f"{RESOURCE_PACKAGE}/index/migrations"
# Tesseract's program folder: only tesseract.exe and its DLLs are copied (no training tools).
TESSERACT_TARGET = f"{RESOURCE_PACKAGE}/tesseract"
TESSDATA_TARGET = f"{RESOURCE_PACKAGE}/tessdata"
# Language files of the chosen model (Settings.tessdata_model); osd.traineddata for orientation.
TESSDATA_FILES: tuple[str, ...] = ("vie.traineddata", "eng.traineddata", "osd.traineddata")
DEFAULT_TESSDATA_MODEL = "fast"
TESSDATA_MODELS: tuple[str, ...] = ("fast", "best")
# Never bundled: the test kit, the test suite, unused Qt and standard-library modules.
EXCLUDED_MODULES: tuple[str, ...] = (
    "docsearch_testkit",
    "tests",
    "pytest",
    "_pytest",
    "hypothesis",
    "tkinter",
    "unittest",
    # Pulled in by PyMuPDF's hooks (layout and Markdown extras); the app uses only the core
    # pymupdf module. Test-only font data is not needed at run time either. pydantic is NOT
    # excluded: typer 0.29 needs it for its parameter types. mypy only comes in through the
    # pydantic plugin hook and is never run by the app.
    "pymupdf.layout",
    "pymupdf_layout",
    "pymupdf4llm",
    "pymupdf_fonts",
    "mypy",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtNetwork",
    "PySide6.QtMultimedia",
    "PySide6.Qt3DCore",
    "PySide6.QtQuick3D",
    "PySide6.QtDesigner",
)
# Data folders that PyMuPDF's hooks collect for the excluded extras (models, Markdown tools);
# excluding the modules does not drop their data files, so the spec filters them by prefix.
EXCLUDED_DATA_PREFIXES: tuple[str, ...] = (
    "pymupdf/layout",
    "pymupdf_layout",
    "pymupdf4llm",
    "pymupdf_fonts",
)
# User guides (docs/user-guide*.md) and their pictures (docs/img/gui/guide-*.png), M8-T15.
# Both sit in the bundle folder "docs", where gui/help.py looks for them (paths.docs_dir).
GUIDE_SOURCE = "docs"
GUIDE_TARGET = "docs"
GUIDE_IMAGE_SOURCE = "docs/img/gui"
GUIDE_IMAGE_TARGET = "docs/img/gui"
# Agent command files (M11-T10, D-081): every *.md under AGENTS_SOURCE is bundled, keeping its
# sub-folders, so the app folder holds integrations/agents/AGENTS.md and claude-code/docsearch.md.
AGENTS_SOURCE = "integrations/agents"
AGENTS_TARGET = "integrations/agents"
# Licence files copied next to the programs by scripts/build.ps1.
LICENCE_FILES: tuple[str, ...] = ("LICENSE", "THIRD_PARTY_NOTICES.md")
LICENCE_TEXT_DIR = "licenses"
# SumatraPDF's own installer (D-072): a build input, offered by the setup, never part of the app.
PREREQ_DIR = "dist/prereq"
SUMATRA_INSTALLER_NAME = "SumatraPDF-install.exe"
# 7-Zip's console program and its DLL (M9-T07, D-073): bundled under the resource folder so
# archives.sevenzip_tool.find_7z finds them. The licence is copied next to the programs.
SEVENZIP_TARGET = f"{RESOURCE_PACKAGE}/tools/7zip"
SEVENZIP_FILES: tuple[str, ...] = ("7z.exe", "7z.dll")
SEVENZIP_LICENCE_NAME = "7-Zip-License.txt"
# The app icon (M10-T09): drawn by scripts/make_app_icon.py, git-ignored, never committed.
ICON_FILE = "build/icon/DocSearch.ico"
# The app icon pictures (D-096): gui/icons.py reads them at run time from resource_dir().
ICON_SOURCE = "src/docsearch/gui/resources/icons"
ICON_TARGET = f"{RESOURCE_PACKAGE}/gui/resources/icons"
# The bundled fonts (M14-T01, D-103): gui/theme/fonts.py reads them from resource_dir().
FONT_SOURCE = "src/docsearch/gui/resources/fonts"
FONT_TARGET = f"{RESOURCE_PACKAGE}/gui/resources/fonts"
