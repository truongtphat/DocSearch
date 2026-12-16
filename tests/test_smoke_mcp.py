"""The MCP smoke script answers ``initialize`` from a real server process (M12-T10, D-088).

``build/smoke_mcp.py`` is the check that ``scripts/build.ps1`` runs on the packaged
``docsearch-cli.exe``. Here it runs against the dev program (``python -m docsearch``) with a temp
data folder, and its reply checks are tested with fixed lines.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[1]
SMOKE_FILE = REPO / "build" / "smoke_mcp.py"
BUILD_SCRIPT = REPO / "scripts" / "build.ps1"


def _load_smoke() -> ModuleType:
    spec = importlib.util.spec_from_file_location("smoke_mcp", SMOKE_FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["smoke_mcp"] = module  # dataclasses and reloads look the module up
    spec.loader.exec_module(module)
    return module


smoke = _load_smoke()


def _reply(**fields: object) -> bytes:
    return (json.dumps({"jsonrpc": "2.0", "id": 1, **fields}) + "\n").encode("utf-8")


GOOD_REPLY = _reply(result={"protocolVersion": "2025-11-25", "serverInfo": {"name": "DocSearch"}})


def test_dev_program_answers_initialize_with_the_docsearch_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "data"

    code = smoke.main(["--python-module", sys.executable, str(data)])

    output = capsys.readouterr().out
    assert code == 0, output
    assert "MCP SMOKE OK" in output
    assert data.is_dir()


def test_a_missing_program_fails_with_one_reason_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "no-such-python.exe"

    code = smoke.main(["--python-module", str(missing), str(tmp_path / "data")])

    output = capsys.readouterr().out
    assert code == 1
    assert output.startswith("MCP SMOKE FAILED: the program could not be started")
    assert "MCP SMOKE OK" not in output


def test_a_data_folder_with_files_is_refused_before_any_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "existing.txt").write_text("not empty", encoding="utf-8")

    code = smoke.main(["--python-module", sys.executable, str(data)])

    assert code == 1
    assert "the data folder is not empty" in capsys.readouterr().out


def test_wrong_arguments_give_the_usage_exit_code(capsys: pytest.CaptureFixture[str]) -> None:
    assert smoke.main([]) == 2
    assert smoke.main(["--python-module", "python.exe"]) == 2
    assert "usage: smoke_mcp.py" in capsys.readouterr().err


def test_one_good_reply_line_passes() -> None:
    assert smoke.check_reply(GOOD_REPLY) is None


@pytest.mark.parametrize(
    ("stdout", "reason"),
    [
        (b"", "expected one line on stdout, got 0"),
        (GOOD_REPLY + GOOD_REPLY, "expected one line on stdout, got 2"),
        (b"starting up\n" + GOOD_REPLY, "expected one line on stdout, got 2"),
        (b"not json\n", "stdout is not JSON"),
        (b'{"jsonrpc": "1.0", "id": 1, "result": {}}\n', "the reply is not JSON-RPC 2.0"),
        (_reply(error={"code": -32603, "message": "x"}), "the server replied with an error"),
        (_reply(result={"serverInfo": {"name": "Other"}}), "serverInfo.name is not DocSearch"),
        (_reply(result={}), "serverInfo.name is not DocSearch"),
    ],
)
def test_bad_stdout_gives_one_reason(stdout: bytes, reason: str) -> None:
    assert smoke.check_reply(stdout) == reason


def test_the_initialize_line_is_a_legacy_request_with_the_smoke_client() -> None:
    request = json.loads(smoke.initialize_line().decode("utf-8"))

    assert request["method"] == "initialize"
    assert request["params"]["protocolVersion"] == "2025-11-25"
    assert request["params"]["clientInfo"] == {"name": "smoke", "version": "1"}


def test_build_script_runs_the_smoke_on_the_packaged_cli() -> None:
    text = BUILD_SCRIPT.read_text(encoding="utf-8")

    assert "== smoke: mcp serve answers initialize" in text
    assert "build\\smoke_mcp.py" in text
    assert 'Fail-Build "smoke mcp"' in text
