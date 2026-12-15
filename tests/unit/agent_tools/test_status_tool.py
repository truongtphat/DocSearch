"""index_status: the numbers equal those of ``docsearch status --json`` (M12-T02)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from docsearch.agent_tools.base import ToolRegistry
from docsearch.agent_tools.status_tool import IndexStatusTool
from docsearch.cli.commands.status_cmd import report_to_dict
from docsearch.domain.agent import AgentAccess
from docsearch.services.status import StatusService
from tests.unit.agent_tools._agent_seed import connect_to, seed_index

SHARED_OCR_KEYS = ("done", "total", "running", "failed", "paused")


def _registry(db: Path, *, exists: bool) -> ToolRegistry:
    status = StatusService(connect=connect_to(db), exists=lambda: exists)
    return ToolRegistry([IndexStatusTool(status)])


def _status_of(db: Path, *, exists: bool = True) -> tuple[dict[str, object], dict[str, object]]:
    """The tool's data and the CLI's JSON for the same index."""
    result = _registry(db, exists=exists).call("index_status", None, AgentAccess.DETAILS)
    cli = report_to_dict(StatusService(connect=connect_to(db), exists=lambda: exists).snapshot())
    return result.data, cli


def test_numbers_equal_the_cli_status_for_a_seeded_index(tmp_path: Path) -> None:
    seed_index(tmp_path)
    data, cli = _status_of(tmp_path / "index.db")
    assert data["indexed"] is True
    assert data["indexed"] == cli["indexed"]
    assert data["pages"] == cli["pages"] == 5
    assert data["files_by_state"] == cli["files_by_state"]
    assert data["files_by_kind"] == cli["files_by_kind"]
    assert data["problems_by_reason"] == cli["failures_by_reason"]
    cli_ocr = cast("dict[str, object]", cli["ocr"])
    data_ocr = cast("dict[str, object]", data["ocr"])
    for key in SHARED_OCR_KEYS:
        assert data_ocr[key] == cli_ocr[key], key


def test_files_by_state_counts_the_complete_files(tmp_path: Path) -> None:
    seed_index(tmp_path)
    data, _cli = _status_of(tmp_path / "index.db")
    files_by_state = cast("dict[str, int]", data["files_by_state"])
    assert files_by_state["complete"] == 4


def test_waiting_is_the_rest_of_the_ocr_queue_and_never_negative(tmp_path: Path) -> None:
    seed_index(tmp_path)
    data, _cli = _status_of(tmp_path / "index.db")
    ocr = cast("dict[str, object]", data["ocr"])
    assert ocr["waiting"] == 0
    assert ocr["total"] == ocr["done"] == 0


def test_indexer_step_is_none_when_the_daemon_wrote_nothing(tmp_path: Path) -> None:
    seed_index(tmp_path)
    data, _cli = _status_of(tmp_path / "index.db")
    assert data["indexer_step"] is None


def test_an_empty_index_reports_not_indexed(tmp_path: Path) -> None:
    data, cli = _status_of(tmp_path / "index.db", exists=False)
    assert data["indexed"] is False
    assert cli["indexed"] is False
    assert data["files_by_state"] == {}
    assert data["pages"] == 0


def test_status_carries_no_paths_and_no_text(tmp_path: Path) -> None:
    seed_index(tmp_path)
    data, _cli = _status_of(tmp_path / "index.db")
    rendered = json.dumps(data)
    assert "D:" not in rendered
    assert "Hoso" not in rendered
    assert "2024" not in rendered


def test_the_tool_result_has_no_text_and_no_count(tmp_path: Path) -> None:
    seed_index(tmp_path)
    result = _registry(tmp_path / "index.db", exists=True).call(
        "index_status", {}, AgentAccess.TEXT
    )
    assert result.data["indexed"] is True
    assert (result.count, result.text_returned) == (0, False)
