"""The state of the slim status footer (M14-T06). No Qt: the widgets only draw these values.

``footer_state`` maps the status line and the daemon state to one sentence, one dot and one
button. Every daemon state gives exactly one row of the table in the milestone brief.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from docsearch.gui.viewmodels.activity_vm import StatusLine
from docsearch.services.daemon import DaemonState

FIRST_INDEX_KEY = "status.first_index"
IDLE_KEY = "status.idle"


class FooterDot(StrEnum):
    """The status dot: ready, busy, paused or stopped."""

    READY = "ready"
    BUSY = "busy"
    PAUSED = "paused"
    STOPPED = "stopped"


class PauseButton(StrEnum):
    """What the one footer button does: pause, resume (OCR), start the stopped indexer, or none."""

    PAUSE = "pause"
    RESUME = "resume"
    START = "start"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class FooterState:
    """What the footer draws: a sentence (catalog key and parameters), a dot and one button."""

    text_key: str
    params: Mapping[str, object]
    dot: FooterDot
    button: PauseButton
    button_enabled: bool


def footer_state(line: StatusLine, daemon: DaemonState) -> FooterState:
    """The footer for ``line`` (from ``status_line``) and the daemon state.

    Stopped: the dot is stopped and the button starts the indexer. A first index that has not
    started yet has no button. Paused OCR offers Resume. Any other running state offers Pause,
    with a busy dot while work goes on and a ready dot when nothing waits.
    """
    if daemon is DaemonState.STOPPED:
        return _state(line, FooterDot.STOPPED, PauseButton.START, enabled=True)
    if line.text_key == FIRST_INDEX_KEY:
        return _state(line, FooterDot.BUSY, PauseButton.NONE, enabled=False)
    if line.paused:
        return _state(line, FooterDot.PAUSED, PauseButton.RESUME, enabled=True)
    dot = FooterDot.READY if line.text_key == IDLE_KEY else FooterDot.BUSY
    return _state(line, dot, PauseButton.PAUSE, enabled=True)


def _state(line: StatusLine, dot: FooterDot, button: PauseButton, *, enabled: bool) -> FooterState:
    return FooterState(
        text_key=line.text_key,
        params=dict(line.params),
        dot=dot,
        button=button,
        button_enabled=enabled,
    )
