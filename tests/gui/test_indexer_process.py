"""The indexer process wrapper: start, stop and the real daemon in a child process (M5-T01)."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.gui.container import build_gui_container
from docsearch.gui.indexer_process import DAEMON_ARGS, STOP_WAIT_SECONDS, IndexerProcess
from docsearch.services.daemon import DaemonState

ENV_CONFIG = "DOCSEARCH_CONFIG"
REAL_DAEMON_START_SECONDS = 60.0


class FakeHandle:
    """A process that exits only when terminated (or when ``exit_on_stop`` says so)."""

    def __init__(self, exit_on_stop: Callable[[], bool]) -> None:
        self.exited = False
        self.terminate_calls = 0
        self._exit_on_stop = exit_on_stop

    def poll(self) -> int | None:
        if not self.exited and self._exit_on_stop():
            self.exited = True
        return 0 if self.exited else None

    def terminate(self) -> None:
        self.terminate_calls += 1
        self.exited = True


class Recorder:
    """Collects what the process wrapper asked for."""

    def __init__(self, exit_on_stop: bool = False) -> None:
        self.exit_on_stop = exit_on_stop
        self.stop_requests = 0
        self.resets = 0
        self.launches: list[tuple[str, ...]] = []
        self.handles: list[FakeHandle] = []
        self.clock_now = 0.0

    def stop_requested(self) -> bool:
        return self.stop_requests > 0 and self.exit_on_stop

    def launch(self, args: Sequence[str]) -> FakeHandle:
        self.launches.append(tuple(args))
        handle = FakeHandle(self.stop_requested)
        self.handles.append(handle)
        return handle

    def stop(self) -> None:
        self.stop_requests += 1

    def reset(self) -> None:
        self.resets += 1

    def clock(self) -> float:
        return self.clock_now

    def sleep(self, seconds: float) -> None:
        self.clock_now += seconds


def _process(recorder: Recorder, state: DaemonState = DaemonState.STOPPED) -> IndexerProcess:
    return IndexerProcess(
        launcher=recorder.launch,
        state=lambda: state,
        stop=recorder.stop,
        reset=recorder.reset,
        clock=recorder.clock,
        sleep=recorder.sleep,
    )


def test_start_launches_the_daemon_command_once() -> None:
    recorder = Recorder()
    process = _process(recorder)

    process.start()

    assert recorder.launches == [DAEMON_ARGS]
    assert recorder.resets == 1
    assert process.is_running()


def test_start_is_a_no_op_while_the_index_reports_a_live_daemon() -> None:
    recorder = Recorder()
    process = _process(recorder, state=DaemonState.RUNNING)

    process.start()

    assert recorder.launches == []
    assert recorder.resets == 0
    assert not process.is_running()


@pytest.mark.parametrize("state", [DaemonState.IDLE, DaemonState.RUNNING])
def test_start_is_a_no_op_for_both_live_states(state: DaemonState) -> None:
    recorder = Recorder()

    _process(recorder, state=state).start()

    assert recorder.launches == []


def test_start_does_not_launch_twice_while_our_process_runs() -> None:
    recorder = Recorder()
    process = _process(recorder)
    process.start()

    process.start()

    assert len(recorder.launches) == 1


def test_stop_writes_the_stop_request_and_waits_for_exit() -> None:
    recorder = Recorder(exit_on_stop=True)
    process = _process(recorder)
    process.start()

    process.stop()

    assert recorder.stop_requests == 1
    assert recorder.handles[0].terminate_calls == 0
    assert not process.is_running()


def test_stop_terminates_a_process_that_does_not_exit() -> None:
    recorder = Recorder(exit_on_stop=False)
    process = _process(recorder)
    process.start()

    process.stop()

    assert recorder.stop_requests == 1
    assert recorder.handles[0].terminate_calls == 1
    assert recorder.clock_now >= STOP_WAIT_SECONDS
    assert not process.is_running()


def test_stop_without_our_process_only_writes_the_request() -> None:
    recorder = Recorder()

    _process(recorder).stop()

    assert recorder.stop_requests == 1
    assert recorder.handles == []


@pytest.mark.slow
def test_real_daemon_process_starts_and_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Start ``docsearch index --daemon`` as a real child process, then stop it."""
    roots = tmp_path / "roots"
    roots.mkdir()
    config_file = tmp_path / "config.toml"
    write_settings(Settings(roots=(roots,)), config_file)
    monkeypatch.setenv(ENV_CONFIG, str(config_file))
    gui = build_gui_container(load_settings(config_file))
    try:
        gui.shell.start_indexer()
        deadline = time.monotonic() + REAL_DAEMON_START_SECONDS
        while gui.indexer.daemon_state() is DaemonState.STOPPED:
            if time.monotonic() > deadline:
                pytest.fail("the daemon never reported a heartbeat")
            time.sleep(0.5)

        gui.shell.stop_indexer()

        assert not gui.indexer.is_running()
        assert gui.indexer.daemon_state() is DaemonState.STOPPED
    finally:
        gui.shell.stop_indexer()


class _CrashedHandle:
    """A process that has already ended with an error code."""

    def poll(self) -> int | None:
        return 3

    def terminate(self) -> None:
        """Nothing to end."""


def test_an_indexer_that_dies_is_logged_with_its_exit_code(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # M10-T07: the indexer runs without a console, so its end must reach the log.
    process = IndexerProcess(
        launcher=lambda _args: _CrashedHandle(),
        state=lambda: DaemonState.STOPPED,
        stop=lambda: None,
    )
    process.start()

    with caplog.at_level("WARNING", logger="docsearch.gui.indexer"):
        assert process.is_running() is False

    assert "indexer process ended with exit code 3" in caplog.text
