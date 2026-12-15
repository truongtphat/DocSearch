"""The call rate limit: a sliding window over tools/call, refused calls not counted (M12-T03)."""

from __future__ import annotations

from pathlib import Path

from docsearch.mcp.calls import RATE_MESSAGE
from docsearch.mcp.limits import CallRateLimiter
from tests.unit.mcp._mcp_support import (
    approved_access,
    build_session,
    result_of,
    tool_call,
)


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_thirty_calls_pass_the_thirty_first_is_refused_and_the_window_reopens() -> None:
    clock = FakeClock()
    limiter = CallRateLimiter(max_calls=30, window_seconds=10.0, clock=clock)
    assert all(limiter.allow() for _ in range(30))
    assert limiter.allow() is False
    clock.now = 10.0
    assert limiter.allow() is True


def test_a_refused_call_is_not_counted() -> None:
    clock = FakeClock()
    limiter = CallRateLimiter(max_calls=2, window_seconds=10.0, clock=clock)
    assert limiter.allow() and limiter.allow()
    assert limiter.allow() is False
    clock.now = 5.0
    assert limiter.allow() is False
    clock.now = 10.0
    assert limiter.allow() is True
    assert limiter.allow() is True
    assert limiter.allow() is False


def test_session_answers_the_rate_message_as_a_tool_error(tmp_path: Path) -> None:
    db, access = approved_access(tmp_path)
    clock = FakeClock()
    session = build_session(db, access, limiter=CallRateLimiter(2, 10.0, clock), clock=clock)
    assert result_of(session.handle(tool_call("index_status", id=1)))["isError"] is False
    assert result_of(session.handle(tool_call("index_status", id=2)))["isError"] is False
    body = result_of(session.handle(tool_call("index_status", id=3)))
    assert body["isError"] is True
    assert body["structuredContent"] == {"error": RATE_MESSAGE}
