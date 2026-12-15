"""The ``index_status`` tool: the numbers of ``docsearch status`` for agents (M12-T02).

Counts, states and labels only: no file names, no paths and no timestamps of the last run.
The keys and values equal the matching ones of the CLI's ``report_to_dict``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from docsearch.agent_tools.base import ToolResult
from docsearch.domain.agent import AgentAccess
from docsearch.domain.status import StatusReport
from docsearch.services.status import StatusService

_SCHEMA: Final[Mapping[str, object]] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {},
}


class IndexStatusTool:
    """Reports how much is indexed and how far OCR has got. Implements ``Tool`` (base.py)."""

    name: str = "index_status"
    description: str = (
        "Report how much is indexed: files by state and type, pages, OCR progress, problems "
        "by reason and what the indexer is doing. Counts only, no file names or paths."
    )

    def __init__(self, status: StatusService) -> None:
        self._status = status

    def input_schema(self) -> Mapping[str, object]:
        """No arguments."""
        return _SCHEMA

    def available(self, access: AgentAccess) -> bool:
        """Listed and callable for file details and for document text."""
        return access is not AgentAccess.NONE

    def run(self, arguments: Mapping[str, object], access: AgentAccess) -> ToolResult:
        """The status snapshot as counts. Carries no text at any access level."""
        return ToolResult(data=status_data(self._status.snapshot()), count=0, text_returned=False)


def status_data(report: StatusReport) -> dict[str, object]:
    """The status report as the tool returns it (same numbers as ``report_to_dict``)."""
    ocr = report.ocr
    waiting = max(0, ocr.total - ocr.done - ocr.failed - ocr.running)
    return {
        "indexed": report.indexed,
        "files_by_state": {state.value: count for state, count in report.files_by_state.items()},
        "files_by_kind": {kind.value: count for kind, count in report.files_by_kind.items()},
        "pages": report.pages,
        "ocr": {
            "done": ocr.done,
            "total": ocr.total,
            "waiting": waiting,
            "running": ocr.running,
            "failed": ocr.failed,
            "paused": ocr.paused,
        },
        "problems_by_reason": {
            reason.value: count for reason, count in report.failures_by_reason.items()
        },
        "indexer_step": None if report.step is None else str(report.step),
    }
