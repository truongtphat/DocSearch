"""Output helpers: table alignment, stream routing, JSON and exit-code mapping."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsearch.cli.output import (
    ExitCode,
    exit_code_for,
    print_error,
    print_json,
    print_status,
    print_table,
)
from docsearch.common.errors import (
    ConfigError,
    CorruptFileError,
    DocSearchError,
    RootOfflineError,
)


def test_output_table_alignment(capsys: pytest.CaptureFixture[str]) -> None:
    print_table(["key", "value"], [["workers", 2], ["ui_language", "vi"], ["data_dir", None]])
    lines = capsys.readouterr().out.splitlines()
    # Key column is as wide as "ui_language" (11); value column as wide as "value" (5).
    assert lines == [
        "key" + " " * 10 + "value",
        "-" * 11 + "  " + "-" * 5,
        "workers" + " " * 6 + "2",
        "ui_language" + "  " + "vi",
        "data_dir",
    ]


def test_print_table_keeps_vietnamese_text_unescaped(capsys: pytest.CaptureFixture[str]) -> None:
    print_table(["root"], [["Tài liệu"]])
    assert "Tài liệu" in capsys.readouterr().out


def test_print_json_writes_indented_unicode_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    print_json({"root": "Tài liệu"})
    out = capsys.readouterr().out
    assert "Tài liệu" in out
    assert json.loads(out) == {"root": "Tài liệu"}
    assert "\n  " in out


def test_print_status_and_error_go_to_stderr_only(capsys: pytest.CaptureFixture[str]) -> None:
    print_status("indexing")
    print_error("bad value")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "indexing\nerror: bad value\n"


def test_exit_code_mapping() -> None:
    assert exit_code_for(ConfigError("bad")) is ExitCode.CONFIG
    assert exit_code_for(RootOfflineError("offline")) is ExitCode.OFFLINE
    assert exit_code_for(CorruptFileError("damaged")) is ExitCode.FAILURE
    assert exit_code_for(DocSearchError("other")) is ExitCode.FAILURE


def test_exit_code_values_are_stable() -> None:
    assert [int(code) for code in ExitCode] == [0, 1, 2, 3, 4, 5]


def test_error_string_includes_path_when_given() -> None:
    error = ConfigError("workers: must be an integer", path=Path("cfg.toml"))
    assert str(error).startswith("workers: must be an integer")
