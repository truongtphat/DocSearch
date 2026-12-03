"""Tests for application data locations."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common import paths
from docsearch.common.paths import ENV_DATA_DIR


def test_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path))
    assert paths.app_data_dir() == tmp_path
    assert paths.config_path() == tmp_path / "config.toml"
    assert paths.db_path() == tmp_path / "index.db"
    assert paths.logs_dir() == tmp_path / "logs"
    assert paths.cache_dir() == tmp_path / "cache"
    assert paths.logs_dir().is_dir()
    assert paths.cache_dir().is_dir()
    assert paths.app_data_dir().is_dir()


def test_default_uses_localappdata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_DATA_DIR, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.app_data_dir() == tmp_path / "DocSearch"
    assert paths.db_path() == tmp_path / "DocSearch" / "index.db"
    assert paths.logs_dir() == tmp_path / "DocSearch" / "logs"
    assert (tmp_path / "DocSearch" / "logs").is_dir()


def test_fallback_without_localappdata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_DATA_DIR, raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda _cls: tmp_path))
    assert paths.app_data_dir() == tmp_path / ".local" / "share" / "DocSearch"
    assert paths.app_data_dir().is_dir()
