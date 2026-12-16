"""The numbers of the Overview tab (M8-T06). No Qt and no I/O.

``overview_of`` turns one status report into what the Overview shows: four numbers, the file
kinds, the file states and the most common failure reasons. The numbers are the ones
``docsearch status`` prints, so the two interfaces agree. ``OverviewViewModel`` hands the
Overview to its page. It takes the shell's one-second reads only while the Overview is visible.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from docsearch.common.observable import Observable
from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.status import StatusReport
from docsearch.gui.viewmodels.shell_vm import ShellState

REASON_LIMIT = 6
# Slices of the file-type chart, in display order. DOC and DOCX are both one "Word" slice.
KIND_ORDER: tuple[FileKind, ...] = (FileKind.PDF, FileKind.DOCX, FileKind.XLSX, FileKind.UNKNOWN)
WORD_KINDS: frozenset[FileKind] = frozenset({FileKind.DOC, FileKind.DOCX})
XML_KINDS: frozenset[FileKind] = frozenset({FileKind.EINVOICE, FileKind.OTHER_XML})
# Slices of the file-state chart, in display order. FAILED files are shown as problems instead.
STATE_ORDER: tuple[FileState, ...] = (
    FileState.COMPLETE,
    FileState.TEXT_DONE,
    FileState.OCR_PENDING,
    FileState.PENDING,
    FileState.OFFLINE,
)


@dataclass(frozen=True, slots=True)
class Overview:
    """Everything the Overview tab shows, computed from one status report.

    Attributes:
        indexed: False when no index exists yet; the page then shows the empty state.
        files: Non-failed files (sum of the kinds).
        pages: Pages, sections and sheets of all files.
        ocr_waiting: Pages still waiting for OCR.
        ocr_paused: True when the OCR workers are paused.
        problems: Failed paths (sum of the reasons).
        by_kind: ``(kind, count)`` in ``KIND_ORDER``; zero slices are dropped unless all are zero.
        by_state: ``(state, count)`` in ``STATE_ORDER``, only the states with files.
        by_reason: ``(reason, count)`` for the most common reasons, most common first.
        more_reasons: Reasons left out of ``by_reason``.
    """

    indexed: bool
    files: int
    pages: int
    ocr_waiting: int
    ocr_paused: bool
    problems: int
    by_kind: tuple[tuple[FileKind, int], ...]
    by_state: tuple[tuple[FileState, int], ...]
    by_reason: tuple[tuple[FailureReason, int], ...]
    more_reasons: int


def overview_of(report: StatusReport) -> Overview:
    """The Overview numbers of ``report``."""
    reasons, more = _by_reason(report.failures_by_reason)
    return Overview(
        indexed=report.indexed,
        files=sum(report.files_by_kind.values()),
        pages=report.pages,
        ocr_waiting=report.ocr.remaining,
        ocr_paused=report.ocr.paused,
        problems=sum(report.failures_by_reason.values()),
        by_kind=_by_kind(report.files_by_kind),
        by_state=_by_state(report.files_by_state),
        by_reason=reasons,
        more_reasons=more,
    )


def kind_count(overview: Overview, kind: FileKind) -> int:
    """How many files of ``kind`` the Overview counts (0 when the kind has no slice)."""
    return dict(overview.by_kind).get(kind, 0)


def _slice_kind(kind: FileKind) -> FileKind:
    """XML files (e-invoices and other XML) have no slice of their own: they count as other."""
    if kind in XML_KINDS:
        return FileKind.UNKNOWN
    return FileKind.DOCX if kind in WORD_KINDS else kind


def _by_kind(
    files_by_kind: Mapping[FileKind, int],
) -> tuple[tuple[FileKind, int], ...]:
    totals = dict.fromkeys(KIND_ORDER, 0)
    for kind, count in files_by_kind.items():
        totals[_slice_kind(kind)] += count
    shown = tuple((kind, totals[kind]) for kind in KIND_ORDER if totals[kind] > 0)
    if shown:
        return shown
    return tuple((kind, 0) for kind in KIND_ORDER)


def _by_state(
    files_by_state: Mapping[FileState, int],
) -> tuple[tuple[FileState, int], ...]:
    return tuple(
        (state, files_by_state.get(state, 0))
        for state in STATE_ORDER
        if files_by_state.get(state, 0) > 0
    )


def _by_reason(
    failures: Mapping[FailureReason, int],
) -> tuple[tuple[tuple[FailureReason, int], ...], int]:
    """The top ``REASON_LIMIT`` reasons (count descending, then name) and how many were left."""
    ranked = sorted(
        ((reason, count) for reason, count in failures.items() if count > 0),
        key=lambda item: (-item[1], item[0].value),
    )
    return tuple(ranked[:REASON_LIMIT]), max(0, len(ranked) - REASON_LIMIT)


class ShellSource(Protocol):
    """The part of ``ShellViewModel`` the Overview uses: the last state and its change events."""

    @property
    def state(self) -> ShellState:
        """The state read by the last shell refresh."""
        ...

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` after every shell read; returns an unsubscribe function."""
        ...


class OverviewViewModel:
    """The Overview numbers. Recomputed on shell reads only while the Overview is visible."""

    def __init__(self, shell: ShellSource) -> None:
        self._shell = shell
        self._visible = False
        self._overview = overview_of(shell.state.status)
        self._changed: Observable[None] = Observable()
        # The shell lives as long as the app, so the subscription is never removed.
        shell.subscribe(self._on_shell)

    @property
    def overview(self) -> Overview:
        """The numbers as of the last recompute (the last visible shell read)."""
        return self._overview

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` when the numbers were recomputed; returns an unsubscribe function."""
        return self._changed.subscribe(lambda _none: callback())

    def set_visible(self, visible: bool) -> None:
        """Tell the view model whether the Overview is shown. Showing it recomputes the numbers."""
        self._visible = visible
        if visible:
            self._recompute(self._shell.state.status)

    def _on_shell(self, state: ShellState) -> None:
        if self._visible:
            self._recompute(state.status)

    def _recompute(self, report: StatusReport) -> None:
        self._overview = overview_of(report)
        self._changed.notify(None)
