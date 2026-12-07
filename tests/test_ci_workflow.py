"""Static checks of the GitHub installer workflow (M10-T02, D-075).

The workflow runs only on GitHub, so these tests never run it. They parse
``.github/workflows/installer.yml`` and check its triggers, permissions, pinned actions, the
order of the build steps, the artifact upload and the absence of secrets and download URLs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "installer.yml"

PINNED_ACTIONS = {
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
}
USES_PATTERN = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)@([0-9a-f]{40})$")
FORBIDDEN_TEXT = ("secrets.", "GITHUB_TOKEN", "pull_request_target", "http://", "https://")
DOWNLOAD_TOOLS = ("Invoke-WebRequest", "Invoke-RestMethod", "curl ", "wget ")


def _read_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _load() -> dict[str, Any]:
    data = yaml.safe_load(_read_text())
    assert isinstance(data, dict)
    return data


def _triggers(data: dict[str, Any]) -> dict[str, Any]:
    # YAML 1.1 reads the bare key ``on`` as boolean True; accept both spellings.
    value = data.get("on", data.get(True))
    assert isinstance(value, dict), "workflow has no trigger mapping"
    return value


def _steps(data: dict[str, Any]) -> list[dict[str, Any]]:
    job = data["jobs"]["build"]
    return list(job["steps"])


def _step_index(steps: list[dict[str, Any]], needle: str) -> int:
    matches = [i for i, step in enumerate(steps) if needle in str(step.get("run", ""))]
    assert len(matches) == 1, f"expected exactly one step running {needle!r}, got {len(matches)}"
    return matches[0]


def _upload_step(steps: list[dict[str, Any]]) -> dict[str, Any]:
    uploads = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert len(uploads) == 1, "expected exactly one upload-artifact step"
    return uploads[0]


def test_triggers_are_milestone_tags_and_manual_only() -> None:
    triggers = _triggers(_load())
    assert set(triggers) == {"push", "workflow_dispatch"}
    assert triggers["push"] == {"tags": ["M*-done"]}
    assert "pull_request" not in triggers
    assert "pull_request_target" not in triggers
    assert "schedule" not in triggers


def test_top_level_permissions_are_read_only() -> None:
    data = _load()
    assert data["permissions"] == {"contents": "read"}


def test_job_does_not_widen_permissions() -> None:
    job = _load()["jobs"]["build"]
    if "permissions" in job:
        assert job["permissions"] == {"contents": "read"}


def test_concurrency_is_per_ref_without_cancelling() -> None:
    concurrency = _load()["concurrency"]
    assert concurrency["group"] == "installer-${{ github.ref }}"
    assert concurrency["cancel-in-progress"] is False


def test_runner_is_windows() -> None:
    runs_on = str(_load()["jobs"]["build"]["runs-on"])
    assert runs_on.startswith("windows")


def test_every_uses_is_pinned_to_a_commit_sha() -> None:
    steps = _steps(_load())
    uses_values = [str(s["uses"]) for s in steps if "uses" in s]
    assert len(uses_values) == len(PINNED_ACTIONS)
    for value in uses_values:
        match = USES_PATTERN.match(value)
        assert match is not None, f"uses is not owner/repo@<40 hex>: {value}"
        action, sha = match.groups()
        assert PINNED_ACTIONS.get(action) == sha, f"unexpected action or SHA: {action}"


def test_each_uses_line_has_a_version_comment() -> None:
    lines = [line for line in _read_text().splitlines() if re.search(r"^\s*-?\s*uses:", line)]
    assert len(lines) == len(PINNED_ACTIONS)
    for line in lines:
        assert re.search(r"# v\d+(\.\d+)*", line), f"no version comment: {line.strip()}"


def test_no_secrets_tokens_or_downloads_in_the_workflow() -> None:
    text = _read_text()
    for forbidden in FORBIDDEN_TEXT:
        assert forbidden not in text, f"forbidden text in workflow: {forbidden}"
    for tool in DOWNLOAD_TOOLS:
        assert tool not in text, f"download tool in workflow: {tool.strip()}"


def test_build_steps_run_in_order() -> None:
    steps = _steps(_load())
    fetch = _step_index(steps, "scripts/fetch_build_inputs.ps1")
    build = _step_index(steps, "scripts/build.ps1")
    installer = _step_index(steps, "scripts/installer.ps1")
    upload = steps.index(_upload_step(steps))
    assert fetch < build < installer < upload


def test_fetch_step_installs_tools() -> None:
    steps = _steps(_load())
    run = str(steps[_step_index(steps, "scripts/fetch_build_inputs.ps1")]["run"])
    assert "-Dest" in run
    assert "-Install" in run


@pytest.mark.parametrize(
    "argument",
    [
        "-TessdataDir",
        "-TesseractDir",
        "-SevenZipDir",
        "-SumatraInstaller",
    ],
)
def test_build_step_passes_each_input_argument(argument: str) -> None:
    steps = _steps(_load())
    run = str(steps[_step_index(steps, "scripts/build.ps1")]["run"])
    assert argument in run


def test_build_inputs_come_from_the_fetch_folder() -> None:
    steps = _steps(_load())
    run = str(steps[_step_index(steps, "scripts/build.ps1")]["run"])
    assert 'RUNNER_TEMP\\inputs"' in run
    assert "$in\\tessdata_fast" in run
    assert "$in\\tesseract" in run
    assert "$in\\7zip" in run
    assert "$in\\sumatra\\SumatraPDF-install.exe" in run


def test_build_and_installer_stop_on_failure() -> None:
    steps = _steps(_load())
    for needle in ("scripts/build.ps1", "scripts/installer.ps1"):
        run = str(steps[_step_index(steps, needle)]["run"])
        assert "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }" in run


def test_upload_keeps_installer_and_hash_for_90_days() -> None:
    upload = _upload_step(_steps(_load()))
    with_block = upload["with"]
    paths = str(with_block["path"]).split()
    assert "dist/DocSearch-Setup.exe" in paths
    assert "dist/installer.sha256.txt" in paths
    assert with_block["retention-days"] == 90
    assert with_block["if-no-files-found"] == "error"
    assert with_block["name"] == "DocSearch-Setup-${{ github.ref_name }}"
