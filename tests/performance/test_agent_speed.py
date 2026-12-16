"""Speed of an MCP tool call over stdio on a synthetic 500-page index (M12-T09).

``docsearch mcp serve`` runs as a child process over the synthetic index of ``_synthetic_index``.
One initialize, then 25 ``search_documents`` calls, one at a time: each line is written, the reply
is read, and the round trip is timed. The first call is a warm-up and is dropped. The 95th
percentile of the other 24 must stay under the M11 search budget (0.2 s) plus 50 ms for the
protocol. The child gets its own data folder, so the developer's app data is never touched.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Final

import pytest
from tests.performance._synthetic_index import fill_index, page_texts
from tests.unit.mcp._mcp_support import EXAMPLE_AGENT, EXAMPLE_VERSION

from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.index.migrate import discover_migrations
from docsearch.mcp.limits import DEFAULT_MAX_CALLS
from docsearch.services.agent_access import AgentAccessService

CALLS: Final = 25  # one warm-up plus 24 timed calls; under the 30-calls-per-10-s limit
SEED: Final = 12
ROOT: Final = "D:/Tai lieu"  # the root of the synthetic paths in _synthetic_index
M11_SEARCH_BUDGET_SECONDS: Final = 0.2
PROTOCOL_ALLOWANCE_SECONDS: Final = 0.05
P95_BUDGET_SECONDS: Final = M11_SEARCH_BUDGET_SECONDS + PROTOCOL_ALLOWANCE_SECONDS
TIMEOUT_SECONDS: Final = 120
SERVE_ARGS: Final = ["-m", "docsearch", "mcp", "serve"]


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """A data folder with the 500-page index, a config with agents on, Example Agent approved."""
    folder = tmp_path_factory.mktemp("agent_speed")
    fill_index(folder / DB_FILE_NAME, steps=len(discover_migrations()))
    settings = Settings(
        roots=(Path(ROOT),),
        agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION),
    )
    write_settings(settings, folder / "config.toml")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(folder))
        access = AgentAccessService()
        access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
        access.approve(EXAMPLE_AGENT, allow_text=False, accepted_version=WARNING_VERSION)
    yield folder


def _words() -> list[str]:
    """The distinct words of the synthetic pages, sorted so that the draw is repeatable."""
    return sorted({word for text in page_texts() for word in text.split()})


def _queries(count: int) -> list[str]:
    rng = random.Random(SEED)
    words = _words()
    return [rng.choice(words) for _ in range(count)]


def _request(identifier: int, method: str, params: dict[str, object] | None = None) -> bytes:
    message: dict[str, object] = {"jsonrpc": "2.0", "id": identifier, "method": method}
    if params is not None:
        message["params"] = params
    return json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n"


def _send(process: subprocess.Popen[bytes], line: bytes) -> dict[str, Any]:
    """Write one request line, read one reply line and parse it."""
    assert process.stdin is not None
    assert process.stdout is not None
    process.stdin.write(line)
    process.stdin.flush()
    reply: dict[str, Any] = json.loads(process.stdout.readline())
    return reply


def _start(data_dir: Path) -> subprocess.Popen[bytes]:
    env = dict(os.environ)
    env[ENV_DATA_DIR] = str(data_dir)
    env["LOCALAPPDATA"] = str(data_dir)
    with (data_dir / "serve-stderr.txt").open("wb") as stderr:
        return subprocess.Popen(
            [sys.executable, *SERVE_ARGS],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            env=env,
        )


def _timed_calls(data_dir: Path) -> list[float]:
    """Run the handshake and the calls; return the seconds of each timed round trip."""
    process = _start(data_dir)
    # A watchdog kills a server that stops answering, so readline returns and the test fails.
    watchdog = threading.Timer(TIMEOUT_SECONDS, process.kill)
    watchdog.start()
    times: list[float] = []
    try:
        handshake: dict[str, object] = {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": EXAMPLE_AGENT, "version": EXAMPLE_VERSION},
        }
        init = _send(process, _request(1, "initialize", handshake))
        assert "result" in init, init
        assert process.stdin is not None
        process.stdin.write(b'{"jsonrpc": "2.0", "method": "notifications/initialized"}\n')
        process.stdin.flush()
        for number, word in enumerate(_queries(CALLS), start=2):
            call: dict[str, object] = {
                "name": "search_documents",
                "arguments": {"query": word},
            }
            line = _request(number, "tools/call", call)
            started = time.perf_counter()
            reply = _send(process, line)
            elapsed = time.perf_counter() - started
            result = reply["result"]
            assert result["isError"] is False, word
            assert result["structuredContent"]["hits"], word
            times.append(elapsed)
    finally:
        watchdog.cancel()
        if process.stdin is not None:
            process.stdin.close()
        code = process.wait(timeout=TIMEOUT_SECONDS)
    assert code == 0, (data_dir / "serve-stderr.txt").read_text(encoding="utf-8")
    return times[1:]  # the first call is a warm-up


def _p95(times: list[float]) -> float:
    return statistics.quantiles(times, n=20)[18]


def test_the_measurement_stays_within_the_rate_limit() -> None:
    """All the calls of one run fit in the server's window: the limit is not hit."""
    assert len(_queries(CALLS)) == CALLS
    assert CALLS <= DEFAULT_MAX_CALLS


def test_a_tool_call_over_stdio_is_within_the_budget(data_dir: Path) -> None:
    times = _timed_calls(data_dir)

    p95 = _p95(times)
    print(f"\nagent tool p95 over {len(times)} calls: {p95:.3f} s")
    assert len(times) == CALLS - 1
    assert p95 < P95_BUDGET_SECONDS, p95
