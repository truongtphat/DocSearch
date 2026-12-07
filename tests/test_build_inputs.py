"""Static checks of the pinned build inputs and their fetch script (M10-T01, D-075).

The fetch script downloads from the internet, so these tests never run it. They read
``build/build-inputs.json``, ``scripts/fetch_build_inputs.ps1`` and the refreshed
``requirements-dev.lock`` as text and check the entries the brief requires, that the versions
match the committed ``THIRD_PARTY_NOTICES.md``, and that the offline scripts stay offline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "build" / "build-inputs.json"
FETCH = ROOT / "scripts" / "fetch_build_inputs.ps1"
LOCK = ROOT / "requirements-dev.lock"
NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
OFFLINE_SCRIPTS = (ROOT / "scripts" / "build.ps1", ROOT / "scripts" / "installer.ps1")

EXPECTED_NAMES = {
    "sumatra",
    "sevenzip",
    "tesseract",
    "innosetup",
    "tessdata-eng",
    "tessdata-vie",
    "tessdata-osd",
}
ALLOWED_HOSTS = {"www.sumatrapdfreader.org", "github.com", "raw.githubusercontent.com"}
ALLOWED_KINDS = {"file", "msi-extract", "nsis-install", "inno-install"}
ENTRY_KEYS = {"name", "version", "kind", "url", "sha256", "target"}
PINNED_PACKAGES = ("pyinstaller==", "PySide6==", "pymupdf==")
FORBIDDEN_SCRIPT_TEXT = ("secrets", "Invoke-Expression", "iex")


@pytest.fixture(scope="module")
def entries() -> list[dict[str, Any]]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    inputs: list[dict[str, Any]] = data["inputs"]
    return inputs


@pytest.fixture(scope="module")
def fetch_text() -> str:
    return FETCH.read_text(encoding="utf-8")


def _notice_version(row_prefix: str) -> str:
    for line in NOTICES.read_text(encoding="utf-8").splitlines():
        if line.startswith(row_prefix):
            return line.split("|")[2].strip()
    raise AssertionError(f"no notices row starts with {row_prefix!r}")


def test_manifest_is_valid_json_with_the_seven_inputs(entries: list[dict[str, Any]]) -> None:
    assert {entry["name"] for entry in entries} == EXPECTED_NAMES
    assert len(entries) == len(EXPECTED_NAMES)


def test_every_entry_has_the_required_keys(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        assert set(entry) == ENTRY_KEYS, f"{entry.get('name')} has keys {sorted(entry)}"


def test_every_url_is_https_on_an_allowed_host(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        assert entry["url"].startswith("https://"), entry["name"]
        host = entry["url"].split("/")[2]
        assert host in ALLOWED_HOSTS, f"{entry['name']} host {host}"


def test_every_hash_is_64_lowercase_hex(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]), entry["name"]


def test_every_version_appears_in_its_url(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        version = entry["version"]
        assert version in entry["url"], f"{entry['name']} version {version} not in url"


def test_every_kind_is_known_and_targets_are_unique(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        assert entry["kind"] in ALLOWED_KINDS, entry["name"]
    targets = [entry["target"] for entry in entries]
    assert len(set(targets)) == len(targets)


def test_pinned_versions_equal_the_notices_versions(entries: list[dict[str, Any]]) -> None:
    by_name = {entry["name"]: entry["version"] for entry in entries}
    assert by_name["sevenzip"] == _notice_version("| 7-Zip ")
    assert by_name["sumatra"] == _notice_version("| SumatraPDF ")


def test_script_contains_the_hash_download_and_extract_steps(fetch_text: str) -> None:
    for token in (
        "Get-FileHash",
        "SHA256",
        ".part",
        "Move-Item",
        "exit 1",
        "FETCH FAILED",
        "FETCH OK",
        "msiexec",
        '"/a"',
        "-Install",
        "GITHUB_PATH",
        "Invoke-WebRequest",
    ):
        assert token in fetch_text, f"{token} is missing from the fetch script"


def test_script_checks_the_hash_before_it_renames_the_download(fetch_text: str) -> None:
    mismatch = fetch_text.index("-ne $expected")
    rename = fetch_text.index("Move-Item -LiteralPath $part")
    assert mismatch < rename


def test_script_deletes_a_mismatched_download_and_exits_1(fetch_text: str) -> None:
    mismatch = fetch_text.index("-ne $expected")
    branch = fetch_text[mismatch : fetch_text.index("Move-Item -LiteralPath $part")]
    assert "Remove-Item -LiteralPath $part" in branch
    assert "SHA-256 mismatch" in branch
    fail_fetch = fetch_text[fetch_text.index("function Fail-Fetch") :]
    assert "exit 1" in fail_fetch[: fail_fetch.index("\n}")]


def test_script_has_no_secrets_or_code_evaluation(fetch_text: str) -> None:
    # Whole words only: "msiexec" contains the letters "iex" and is allowed.
    for token in FORBIDDEN_SCRIPT_TEXT:
        pattern = rf"\b{re.escape(token)}\b"
        assert not re.search(pattern, fetch_text, re.IGNORECASE), f"{token} is in the fetch script"


def test_script_has_no_machine_path(fetch_text: str) -> None:
    assert "C:\\Users" not in fetch_text


def test_lock_pins_the_build_packages() -> None:
    lock = LOCK.read_text(encoding="utf-8-sig")
    for package in PINNED_PACKAGES:
        assert package in lock, f"{package} is missing from the lock"


def test_lock_has_no_editable_or_local_lines() -> None:
    lines = LOCK.read_text(encoding="utf-8-sig").splitlines()
    assert not [line for line in lines if line.startswith("-e")]
    assert "C:\\Users" not in LOCK.read_text(encoding="utf-8-sig")


@pytest.mark.parametrize("script", OFFLINE_SCRIPTS, ids=lambda path: path.name)
def test_build_and_installer_scripts_stay_offline(script: Path) -> None:
    assert "Invoke-WebRequest" not in script.read_text(encoding="utf-8")


def test_failures_are_reported_as_workflow_annotations(fetch_text: str) -> None:
    # The first GitHub run failed without a readable reason; it must show on the run page.
    assert '$env:GITHUB_ACTIONS -eq "true"' in fetch_text
    assert "::error title=FETCH FAILED::" in fetch_text
    assert 'Fail-Fetch "unexpected"' in fetch_text[fetch_text.index("trap {") :]


def test_downloads_are_retried(fetch_text: str) -> None:
    assert "$downloadAttempts = 3" in fetch_text
    assert "download failed after $downloadAttempts attempts" in fetch_text


def test_tesseract_is_found_where_the_installer_put_it_and_version_checked(
    fetch_text: str,
) -> None:
    # On GitHub the installer ignored /D (M10 first run): look in Program Files and the registry,
    # check the pinned version, then copy into the target folder.
    finder = fetch_text[fetch_text.index("function Find-InstalledTesseract") :]
    assert '"Tesseract-OCR"' in finder
    assert r"HKLM:\SOFTWARE\Tesseract-OCR" in finder
    assert "InstallDir" in finder
    install = fetch_text[fetch_text.index("function Install-Tesseract") :]
    assert "Find-InstalledTesseract $dir" in install
    assert '-notlike "*$($entry.version)*"' in install
    assert "Copy-Item -Path (Join-Path $found" in install
