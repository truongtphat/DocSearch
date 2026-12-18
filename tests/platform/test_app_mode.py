"""Windows app mode (M14-T03): the registry value maps to light or dark; errors give light."""

from __future__ import annotations

import builtins
import sys
from typing import Any

import pytest

from docsearch.platform.app_mode import windows_app_mode


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(0, "dark"), (1, "light"), (None, "light"), (2, "light")],
)
def test_registry_value_maps_to_mode(raw: int | None, expected: str) -> None:
    assert windows_app_mode(lambda: raw) == expected


def test_reader_error_gives_light() -> None:
    def broken() -> int | None:
        raise OSError("value missing")

    assert windows_app_mode(broken) == "light"


def test_non_windows_gives_light_without_importing_winreg(monkeypatch: pytest.MonkeyPatch) -> None:
    imported: list[str] = []
    real_import = builtins.__import__

    def recording_import(name: str, *args: Any, **kwargs: Any) -> Any:
        imported.append(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(builtins, "__import__", recording_import)
    assert windows_app_mode() == "light"
    assert "winreg" not in imported
