"""Static checks of the installer script and its PowerShell driver (M6-T10).

The installer is compiled by Inno Setup, which is not needed for these tests: they read
``build/installer.iss`` and ``scripts/installer.ps1`` as text and check the entries the brief
requires, that the names match the Python code (task name, argv, CLI program), and that no
personal path, network address or network command is written into them.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from docsearch.common.paths import CLI_PROGRAM_NAME
from docsearch.config.settings import Settings
from docsearch.platform.scheduler import SCHEDULED_ARGS, TASK_NAME

ROOT = Path(__file__).resolve().parents[1]
ISS = ROOT / "build" / "installer.iss"
PS1 = ROOT / "scripts" / "installer.ps1"
SECTIONS = (
    "[Setup]",
    "[Languages]",
    "[Tasks]",
    "[Files]",
    "[Icons]",
    "[Registry]",
    "[Run]",
    "[Code]",
)
FORBIDDEN_PATTERNS = (
    re.compile(r"[A-Za-z]:\\Users\\", re.IGNORECASE),
    re.compile(r"\\Users\\[^\\\s\"']+", re.IGNORECASE),
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
)
NETWORK_COMMANDS = (
    "invoke-webrequest",
    "invoke-restmethod",
    "start-bitstransfer",
    "downloadfile",
    "downloadstring",
    "curl",
    "wget",
    "bitsadmin",
)


@pytest.fixture(scope="module")
def iss() -> str:
    return ISS.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def ps1() -> str:
    return PS1.read_text(encoding="utf-8")


def _function(text: str, name: str) -> str:
    """The Pascal function ``name`` up to its ``end;`` (the installer's [Code] helpers)."""
    return text.split(f"function {name}")[1].split("end;", maxsplit=1)[0]


def _define(text: str, name: str) -> str:
    match = re.search(rf'^#define {name} "([^"]*)"', text, re.MULTILINE)
    assert match is not None, f"#define {name} is missing"
    return match.group(1)


def test_required_sections_are_present(iss: str) -> None:
    for section in SECTIONS:
        assert section in iss, f"section {section} is missing"


def test_install_is_per_user_with_default_folder(iss: str) -> None:
    assert "PrivilegesRequired=lowest" in iss
    assert "DefaultDirName={autopf}\\DocSearch" in iss


def test_files_come_from_the_packaged_build(iss: str) -> None:
    assert 'Source: "..\\dist\\DocSearch\\*"' in iss


def test_licence_page_shows_the_licence_file(iss: str) -> None:
    assert "LicenseFile=..\\LICENSE" in iss


def test_shortcuts_start_menu_and_optional_desktop(iss: str) -> None:
    assert '"{group}\\DocSearch"' in iss
    assert '"{userdesktop}\\DocSearch"' in iss
    assert "Tasks: desktopicon" in iss


def test_tray_autostart_option_writes_the_run_key_with_tray_flag(iss: str) -> None:
    assert 'Root: HKCU; Subkey: "Software\\Microsoft\\Windows\\CurrentVersion\\Run"' in iss
    assert '--tray"' in iss
    assert "Tasks: autostart" in iss
    assert "uninsdeletevalue" in iss


def test_nightly_task_uses_the_scheduler_name_and_argv(iss: str) -> None:
    assert _define(iss, "TaskName") == TASK_NAME
    assert "NightlyTaskName = '{#TaskName}'" in iss
    assert "/TN \"' + NightlyTaskName" in iss
    assert " ".join(SCHEDULED_ARGS) in iss
    assert "/SC DAILY" in iss
    assert "/F" in _function(iss, "NightlyParams")


def test_nightly_task_runs_the_cli_program(iss: str) -> None:
    assert _define(iss, "MyCliExe") == CLI_PROGRAM_NAME
    nightly = _function(iss, "NightlyParams")
    assert "CliExe()" in nightly
    assert 'index --scheduled" /F' in nightly


def test_nightly_default_time_matches_the_settings_default(iss: str) -> None:
    assert _define(iss, "NightlyTime") == Settings().nightly_time


def test_firewall_rules_block_outbound_for_both_programs(iss: str) -> None:
    assert _define(iss, "FirewallRuleGui") == "DocSearch block outbound"
    assert "dir=out action=block" in iss
    assert "program=\"' + AppExe()" in iss
    assert "program=\"' + CliExe()" in iss
    assert "delete rule name=" in iss


def test_firewall_failure_is_reported_on_the_final_page(iss: str) -> None:
    assert "NOT added" in iss
    assert "wpFinished" in iss


def test_uninstall_removes_task_and_rules_and_asks_about_data(iss: str) -> None:
    assert "DeleteNightlyTask()" in iss
    assert "RemoveFirewallRulesElevated()" in iss
    assert "usPostUninstall" in iss
    assert "Also delete your search index and searchable copies?" in iss


def test_uninstall_question_defaults_to_no_and_keeps_config(iss: str) -> None:
    assert "MB_YESNO or MB_DEFBUTTON2" in iss
    assert "ConfigFileName = 'config.toml'" in iss
    assert "Answer = IDYES" in iss


def test_uninstall_never_touches_originals(iss: str) -> None:
    uninstall = iss.split("procedure CurUninstallStepChanged")[1]
    assert "original files are never deleted" in uninstall
    assert "DeleteDataExceptConfig(ExpandConstant('{localappdata}\\DocSearch'))" in uninstall


def test_elevation_is_only_for_the_firewall_commands(iss: str) -> None:
    assert iss.count("'runas'") == 2
    assert "PrivilegesRequired=admin" not in iss


def test_script_has_no_personal_paths_urls_or_addresses(iss: str, ps1: str) -> None:
    for text in (iss, ps1):
        for pattern in FORBIDDEN_PATTERNS:
            assert pattern.search(text) is None, f"forbidden pattern {pattern.pattern}"


def test_script_has_no_network_commands(ps1: str) -> None:
    lowered = ps1.lower()
    for command in NETWORK_COMMANDS:
        assert command not in lowered, f"network command {command} in installer.ps1"


def test_driver_reports_not_compiled_with_its_own_exit_code(ps1: str) -> None:
    assert "NOT COMPILED: Inno Setup 6 (ISCC.exe)" in ps1
    assert "$exitNotCompiled = 3" in ps1


def test_driver_finds_a_per_user_inno_setup(ps1: str) -> None:
    # winget installs Inno Setup per user when it is not run as administrator.
    assert 'Join-Path $env:LOCALAPPDATA "Programs\\Inno Setup 6\\ISCC.exe"' in ps1


def test_driver_builds_the_app_when_dist_is_missing(ps1: str) -> None:
    assert "Test-Path -LiteralPath $appDir" in ps1
    assert "build.ps1" in ps1


def test_driver_writes_size_and_sha256_to_the_git_ignored_dist(ps1: str) -> None:
    assert "dist\\installer.sha256.txt" in ps1
    assert "Get-FileHash" in ps1
    assert "SHA256" in ps1


def test_dist_is_git_ignored() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert re.search(r"^dist/$", gitignore, re.MULTILINE) is not None


def _section(text: str, header: str) -> str:
    """The lines of the ``header`` section of the .iss file, up to the next ``[section]`` line."""
    body = text.split(header, maxsplit=1)[1]
    return re.split(r"^\[", body, maxsplit=1, flags=re.MULTILINE)[0]


def _constant(text: str, name: str) -> str:
    """The value of the ``name = '...';`` constant of the [Code] section."""
    match = re.search(rf"^\s*{name} = '([^']*)';", text, re.MULTILINE)
    assert match is not None, f"constant {name} is missing"
    return match.group(1)


def _routine(text: str, name: str) -> str:
    """The Pascal function or procedure ``name`` up to its ``end;``."""
    keyword = "function" if f"function {name}" in text else "procedure"
    return text.split(f"{keyword} {name}")[1].split("end;", maxsplit=1)[0]


def test_setup_refuses_windows_older_than_10(iss: str) -> None:
    assert "MinVersion=10.0" in _section(iss, "[Setup]")


def test_sumatra_installer_is_carried_but_not_installed_with_the_app(iss: str) -> None:
    files = _section(iss, "[Files]")
    line = next(row for row in files.splitlines() if "SumatraPDF-install.exe" in row)
    assert r'Source: "..\dist\prereq\SumatraPDF-install.exe"' in line
    assert "dontcopy" in line
    assert "DestDir" not in line


def test_sumatra_found_checks_the_same_folders_as_the_app(iss: str) -> None:
    found = _function(iss, "SumatraFound")
    for part in (
        r"{localappdata}\SumatraPDF",
        "{commonpf64}",
        "{commonpf32}",
        "HKCU",
        "HKLM",
        "InstallLocation",
    ):
        assert part in found, f"{part} is missing from SumatraFound"


def test_sumatra_page_is_skipped_when_found_and_ticked_by_default(iss: str) -> None:
    init = _routine(iss, "InitializeWizard")
    assert "CreateInputOptionPage(wpSelectTasks" in init
    assert "SumatraPage.Values[0] := True" in init
    assert "SkipSumatraPage" in _function(iss, "ShouldSkipPage")


def test_pdf_viewer_found_checks_user_choice_hkcr_and_open_with(iss: str) -> None:
    found = _function(iss, "PdfViewerFound")
    for part in ("PdfUserChoiceKey", "'ProgId'", "HKCR", "'.pdf'", "OpenWithProgids"):
        assert part in found, f"{part} is missing from PdfViewerFound"
    assert r"FileExts\.pdf\UserChoice" in _constant(iss, "PdfUserChoiceKey")


def test_sumatra_page_is_skipped_when_any_pdf_program_exists(iss: str) -> None:
    assert "SkipSumatraPage := SumatraFound() or PdfViewerFound();" in _routine(
        iss, "InitializeWizard"
    )
    assert "SumatraWasFound" not in iss


def test_sumatra_install_is_silent_and_per_user(iss: str) -> None:
    install = _routine(iss, "InstallSumatra")
    assert "ExtractTemporaryFile" in install
    assert "-install -s" in install
    for body in (install, _routine(iss, "WriteSumatraSettingsIfAbsent")):
        assert "runas" not in body
        assert "ShellExec" not in body


def test_sumatra_settings_written_only_when_absent(iss: str) -> None:
    settings = _routine(iss, "WriteSumatraSettingsIfAbsent")
    assert "if not FileExists" in settings
    assert "CheckForUpdates = false" in settings
    assert "SumatraPDF-settings.txt" in settings


def test_sumatra_failure_is_reported_on_the_final_page(iss: str) -> None:
    assert "SumatraNotInstalled" in _routine(iss, "CurPageChanged")
    assert "SumatraNotInstalled := not InstallSumatra()" in iss


def test_driver_requires_the_prereq_file(ps1: str) -> None:
    assert r'Test-Path -LiteralPath "dist\prereq\SumatraPDF-install.exe"' in ps1
    assert r"dist\prereq\SumatraPDF-install.exe is missing" in ps1


def test_setup_uses_its_own_icon(iss: str) -> None:
    assert r"SetupIconFile=icon\DocSearch-Setup.ico" in _section(iss, "[Setup]")


def test_driver_draws_the_icon_before_compiling(ps1: str) -> None:
    assert "make_app_icon.py --kind installer" in ps1
    assert r"build\icon\DocSearch-Setup.ico" in ps1
    assert ps1.index("make_app_icon.py") < ps1.index("$iscc = Find-Iscc")
