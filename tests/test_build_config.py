"""Static checks of the packaging files (M6-T09). No PyInstaller run happens here.

The spec and the build script are read as text or parsed with ``ast``; the notice generator is
imported from its file and its pure rendering function is called with fake rows.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from docsearch.common.paths import CLI_PROGRAM_NAME, PACKAGE_NAME

REPO = Path(__file__).resolve().parents[1]
BUILD_DIR = REPO / "build"
SPEC = BUILD_DIR / "docsearch.spec"
BUILD_SCRIPT = REPO / "scripts" / "build.ps1"
NOTICES = REPO / "THIRD_PARTY_NOTICES.md"
GEN_NOTICES = REPO / "scripts" / "gen_notices.py"
GPL_TEXT = REPO / "licenses" / "GPL-3.0.txt"
SRC = REPO / "src" / "docsearch"
OFL_TEXTS = ("OFL-BeVietnamPro.txt", "OFL-Inter.txt")  # the fonts' licence texts (D-103)


def _load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up while it executes
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def cfg() -> ModuleType:
    return _load(BUILD_DIR / "build_config.py", "build_config_under_test")


@pytest.fixture(scope="module")
def notices() -> ModuleType:
    return _load(GEN_NOTICES, "gen_notices_under_test")


def _app_imports() -> set[str]:
    """Full names of the modules the product package imports (parsed, never imported)."""
    found: set[str] = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module)
    return found


def test_build_config_excludes_the_test_kit_and_unused_qt(cfg: ModuleType) -> None:
    excluded = set(cfg.EXCLUDED_MODULES)

    assert {"docsearch_testkit", "tests", "unittest", "tkinter"} <= excluded
    assert {"PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets"} <= excluded


def test_build_config_excludes_no_module_the_app_imports(cfg: ModuleType) -> None:
    imported = _app_imports()

    for excluded in cfg.EXCLUDED_MODULES:
        clashes = [name for name in imported if name == excluded or name.startswith(excluded + ".")]
        assert clashes == [], excluded


def test_build_config_bundles_the_chosen_model_and_the_resources(cfg: ModuleType) -> None:
    assert cfg.DEFAULT_TESSDATA_MODEL in cfg.TESSDATA_MODELS
    assert set(cfg.TESSDATA_FILES) == {"vie.traineddata", "eng.traineddata", "osd.traineddata"}
    assert cfg.I18N_TARGET == "docsearch/gui/i18n"
    assert cfg.TESSDATA_TARGET == "docsearch/tessdata"
    assert cfg.TESSERACT_TARGET == "docsearch/tesseract"
    assert cfg.MIGRATIONS_TARGET == "docsearch/index/migrations"


def test_build_config_resource_package_matches_the_runtime_resource_dir(cfg: ModuleType) -> None:
    assert cfg.RESOURCE_PACKAGE == PACKAGE_NAME


def test_build_config_names_two_programs_that_cannot_clash(cfg: ModuleType) -> None:
    gui_file = f"{cfg.APP_NAME}.exe".lower()
    cli_file = f"{cfg.CLI_NAME}.exe".lower()

    assert gui_file != cli_file  # Windows file names are case-blind
    assert CLI_PROGRAM_NAME.lower() == cli_file


def test_build_config_licence_files_exist(cfg: ModuleType) -> None:
    for name in cfg.LICENCE_FILES:
        assert (REPO / name).is_file(), name
    for name in ("AGPL-3.0.txt", "LGPL-3.0.txt", "APACHE-2.0.txt"):
        assert (REPO / cfg.LICENCE_TEXT_DIR / name).is_file(), name


def test_spec_declares_two_programs_and_only_the_gui_is_windowed() -> None:
    tree = ast.parse(SPEC.read_text(encoding="utf-8"), filename=str(SPEC))
    exe_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "EXE"
    ]
    consoles = {}
    for call in exe_calls:
        keywords = {kw.arg: kw.value for kw in call.keywords}
        name_node = keywords["name"]
        console_node = keywords["console"]
        assert isinstance(console_node, ast.Constant)
        assert isinstance(name_node, ast.Attribute)
        consoles[name_node.attr] = console_node.value

    assert consoles == {"APP_NAME": False, "CLI_NAME": True}


def test_spec_uses_one_merged_folder_and_the_shared_excludes() -> None:
    text = SPEC.read_text(encoding="utf-8")

    assert "MERGE(" in text
    assert "COLLECT(" in text
    assert "EXCLUDES = list(cfg.EXCLUDED_MODULES)" in text
    assert "EXCLUDED_DATA_PREFIXES" in text


def test_spec_reads_its_inputs_from_the_environment_set_by_the_script() -> None:
    text = SPEC.read_text(encoding="utf-8")

    for name in (
        "DOCSEARCH_TESSDATA_MODEL",
        "DOCSEARCH_TESSDATA_DIR",
        "DOCSEARCH_TESSERACT_DIR",
    ):
        assert name in text
        assert name in BUILD_SCRIPT.read_text(encoding="utf-8")


def test_build_script_has_every_smoke_check_and_fails_loudly() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    for needle in (
        "--help",
        '"search", "--help"',
        "--list-langs",
        "--smoke",
        "smoke-sample",
        "PYTHONHOME",
        "PYTHONPATH",
        "smokeLimitSeconds",
        "smoke_mcp.py",
        "mcp serve answers initialize",
        "BUILD OK",
        "BUILD FAILED",
    ):
        assert needle in text, needle
    assert "exit 1" in text
    assert "dist\\DocSearch" in text


def test_build_script_bundles_the_licence_files_and_reports_the_size() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    assert "THIRD_PARTY_NOTICES.md" in text
    assert "licenses" in text
    assert "Total size" in text
    assert "Top 10 folders" in text


def test_build_script_forbidden_check_covers_the_test_kit_and_qt_web() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    assert "QtWebEngine" in text
    assert "testkit" in text


def test_build_output_is_ignored_and_the_spec_is_tracked() -> None:
    gitignore = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "build/work/" in gitignore
    assert "dist/" in gitignore
    assert "!build/docsearch.spec" in gitignore
    assert "build/" not in gitignore


def test_notices_name_the_three_copyleft_and_apache_components() -> None:
    text = NOTICES.read_text(encoding="utf-8")

    assert "AGPL-3.0" in text
    assert "LGPL-3.0" in text
    assert "Apache-2.0" in text
    assert "licenses/AGPL-3.0.txt" in text
    assert "source" in text.lower()
    assert "SumatraPDF" in text
    assert "GPL-3.0" in text
    assert "licenses/GPL-3.0.txt" in text


def test_gen_notices_renders_rows_and_source_statement(notices: ModuleType) -> None:
    component = notices.Component("Fake", "fake", "MIT", "https://example.invalid/fake", None)
    text = notices.render_notices([(component, "1.2.3")], repo_url="https://example.invalid/repo")

    assert "| Fake | 1.2.3 | MIT | https://example.invalid/fake | in the package |" in text
    assert "https://example.invalid/repo" in text


def test_gen_notices_without_a_url_has_no_empty_location(notices: ModuleType) -> None:
    text = notices.render_notices([], repo_url="")

    assert "public repository." in text
    assert " at ." not in text


def test_gen_notices_reports_a_missing_package(
    notices: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def absent(dist: str) -> str:
        raise notices.metadata.PackageNotFoundError(dist)

    monkeypatch.setattr(notices, "installed_version", absent)
    rows, missing = notices._rows(None)

    assert rows == []
    assert "tesseract" in missing
    assert "pymupdf" in missing


def test_build_script_requires_the_sumatra_installer_and_keeps_it_out_of_the_app() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    for needle in (
        "SumatraInstaller",
        r"DocSearchDev\sumatra\SumatraPDF-install.exe",
        r"dist\prereq",
        "--sumatra-version",
        "GPL-3.0.txt",
    ):
        assert needle in text, needle
    assert "Start-Process $SumatraInstaller" not in text
    assert "& $SumatraInstaller" not in text


def test_build_config_names_the_prereq_folder_outside_the_app(cfg: ModuleType) -> None:
    assert cfg.PREREQ_DIR == "dist/prereq"
    assert not cfg.PREREQ_DIR.startswith(f"dist/{cfg.APP_NAME}")
    assert cfg.SUMATRA_INSTALLER_NAME == "SumatraPDF-install.exe"


def test_gen_notices_lists_sumatra_with_its_version(notices: ModuleType) -> None:
    text = notices.render_notices([(notices.SUMATRA, "3.5.2")], repo_url="")

    assert "SumatraPDF" in text
    assert "3.5.2" in text
    assert "GPL-3.0" in text
    assert "licenses/GPL-3.0.txt" in text


def test_gen_notices_reports_a_missing_sumatra_version(
    notices: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_tesseract = tmp_path / "tesseract.exe"
    fake_tesseract.write_bytes(b"not run")
    monkeypatch.setattr(notices, "tesseract_version", lambda exe: "tesseract 5.4.0")
    out = tmp_path / "THIRD_PARTY_NOTICES.md"

    code = notices.main(["--out", str(out), "--tesseract-exe", str(fake_tesseract)])

    assert code == 1
    assert "sumatrapdf" in capsys.readouterr().err
    assert not out.exists()


def test_gpl_licence_text_is_complete() -> None:
    text = GPL_TEXT.read_text(encoding="utf-8")

    assert text.lstrip().startswith("GNU GENERAL PUBLIC LICENSE")
    assert "Version 3, 29 June 2007" in text
    assert "END OF TERMS AND CONDITIONS" in text
    assert len(text) > 30_000


def test_build_script_requires_the_sevenzip_files_and_checks_64_bit() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    for needle in (
        "SevenZipDir",
        r"DocSearchDev\7zip",
        "DOCSEARCH_SEVENZIP_DIR",
        "7z.dll",
        "License.txt",
        "0x8664",
        "7z.exe is not 64-bit",
        "--sevenzip-version",
        "7-Zip-License.txt",
        "tools\\7zip\\7z.exe",
    ):
        assert needle in text, needle
    assert '"i"' in text
    assert "(missing $name in $SevenZipDir" in text


def test_build_config_bundles_7zip_under_the_resource_package(cfg: ModuleType) -> None:
    assert f"{PACKAGE_NAME}/tools/7zip" == cfg.SEVENZIP_TARGET
    assert cfg.SEVENZIP_FILES == ("7z.exe", "7z.dll")
    assert cfg.SEVENZIP_LICENCE_NAME == "7-Zip-License.txt"


def test_spec_bundles_both_sevenzip_files_from_the_environment() -> None:
    text = SPEC.read_text(encoding="utf-8")

    assert "DOCSEARCH_SEVENZIP_DIR" in text
    assert "cfg.SEVENZIP_FILES" in text
    assert "cfg.SEVENZIP_TARGET" in text


def test_gen_notices_renders_the_sevenzip_row_and_its_licence(notices: ModuleType) -> None:
    text = notices.render_notices([(notices.SEVENZIP, "24.09")], repo_url="")

    assert "| 7-Zip (7z.exe and 7z.dll, used to extract .7z and .rar archives) | 24.09 |" in text
    assert "licenses/7-Zip-License.txt" in text
    assert "unRAR" in text
    assert "LGPL-2.1-or-later" in text


def test_gen_notices_reports_a_missing_sevenzip_version(
    notices: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_tesseract = tmp_path / "tesseract.exe"
    fake_tesseract.write_bytes(b"not run")
    monkeypatch.setattr(notices, "tesseract_version", lambda exe: "tesseract 5.4.0")
    out = tmp_path / "THIRD_PARTY_NOTICES.md"

    code = notices.main(
        ["--out", str(out), "--tesseract-exe", str(fake_tesseract), "--sumatra-version", "3.5.2"]
    )

    assert code == 1
    assert "7-zip" in capsys.readouterr().err
    assert not out.exists()


def test_spec_sets_icon_on_both_programs(cfg: ModuleType) -> None:
    tree = ast.parse(SPEC.read_text(encoding="utf-8"), filename=str(SPEC))
    exe_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "EXE"
    ]

    assert len(exe_calls) == 2
    for call in exe_calls:
        assert "icon" in {kw.arg for kw in call.keywords}
    assert cfg.ICON_FILE == "build/icon/DocSearch.ico"


def test_build_script_draws_the_icon_before_pyinstaller() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    assert "make_app_icon.py" in text
    assert text.index("make_app_icon.py") < text.index("-m PyInstaller")
    assert r"build\icon\DocSearch.ico" in text


def test_build_config_bundles_the_agent_command_files(cfg: ModuleType) -> None:
    source = REPO / cfg.AGENTS_SOURCE
    spec_text = SPEC.read_text(encoding="utf-8")

    assert source.is_dir()
    assert (source / "AGENTS.md").is_file()
    assert (source / "claude-code" / "docsearch.md").is_file()
    assert "cfg.AGENTS_SOURCE" in spec_text
    assert "cfg.AGENTS_TARGET" in spec_text


def test_build_config_bundles_the_app_icon_pictures(cfg: ModuleType) -> None:
    source = REPO / cfg.ICON_SOURCE
    spec_text = SPEC.read_text(encoding="utf-8")

    assert (source / "app-icon.png").is_file()
    assert (source / "app-icon-small.png").is_file()
    assert cfg.ICON_TARGET == "docsearch/gui/resources/icons"
    assert "cfg.ICON_SOURCE" in spec_text
    assert "cfg.ICON_TARGET" in spec_text


def test_gitignore_ignores_the_drawn_icon_folder() -> None:
    gitignore = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "build/icon/" in gitignore


def test_build_config_bundles_the_fonts_and_their_ofl_texts(cfg: ModuleType) -> None:
    source = REPO / cfg.FONT_SOURCE
    spec_text = SPEC.read_text(encoding="utf-8")
    fonts = (
        "BeVietnamPro-Regular.ttf",
        "BeVietnamPro-Medium.ttf",
        "BeVietnamPro-SemiBold.ttf",
        "Inter-Regular.ttf",
        "Inter-Medium.ttf",
        "Inter-SemiBold.ttf",
    )

    for name in (*fonts, *OFL_TEXTS):
        assert (source / name).is_file(), name
    assert cfg.FONT_TARGET == "docsearch/gui/resources/fonts"
    assert "cfg.FONT_SOURCE" in spec_text
    assert "cfg.FONT_TARGET" in spec_text


def test_build_ships_the_ofl_texts_next_to_the_programs() -> None:
    for name in OFL_TEXTS:
        assert (REPO / "licenses" / name).is_file(), name


def test_gen_notices_lists_both_fonts_under_ofl(notices: ModuleType) -> None:
    text = notices.render_notices(notices.font_rows(), repo_url="")

    assert "| Be Vietnam Pro | static 400, 500, 600 | OFL-1.1 |" in text
    assert "| Inter | static 400, 500, 600 | OFL-1.1 |" in text
    assert "licenses/OFL-BeVietnamPro.txt" in text
    assert "licenses/OFL-Inter.txt" in text


def test_committed_notices_list_both_fonts_under_ofl() -> None:
    text = NOTICES.read_text(encoding="utf-8")

    assert "| Be Vietnam Pro | static 400, 500, 600 | OFL-1.1 |" in text
    assert "| Inter | static 400, 500, 600 | OFL-1.1 |" in text
