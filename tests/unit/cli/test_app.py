"""Root app: help, no-argument behaviour, stream setup and the composition root."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app, configure_utf8, main
from docsearch.cli.output import ExitCode
from docsearch.config.settings import Settings
from docsearch.services.container import build_container


def test_help_lists_config_command(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "config" in result.stdout


def test_no_args_shows_help(runner: CliRunner) -> None:
    result = runner.invoke(app, [])
    assert result.exit_code == ExitCode.USAGE
    assert "Usage" in result.stdout
    assert "config" in result.stdout


class _FakeStream:
    """Stands in for sys.stdout; records the encodings it was reconfigured with."""

    def __init__(self) -> None:
        self.encodings: list[str] = []

    def reconfigure(self, *, encoding: str) -> None:
        self.encodings.append(encoding)


class _PlainStream:
    """A stream without ``reconfigure``, as some redirected streams are."""


def test_configure_utf8_switches_every_stream_that_supports_it() -> None:
    first, second = _FakeStream(), _FakeStream()
    configure_utf8(first, second)
    assert first.encodings == ["utf-8"]
    assert second.encodings == ["utf-8"]


def test_configure_utf8_skips_streams_without_reconfigure() -> None:
    stream = _FakeStream()
    configure_utf8(_PlainStream(), stream)
    assert stream.encodings == ["utf-8"]


def test_main_configures_streams_then_runs_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr("docsearch.cli.app.configure_utf8", lambda *_streams: calls.append("utf8"))
    monkeypatch.setattr("docsearch.cli.app.app", lambda: calls.append("app"))
    main()
    assert calls == ["utf8", "app"]


def test_container_builds_from_settings() -> None:
    settings = Settings(workers=3)
    container = build_container(settings)
    assert container.settings is settings
    assert container.settings.workers == 3
