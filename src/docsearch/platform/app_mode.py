"""Windows app mode (M14-T03): whether Windows asks for light or dark apps.

Windows keeps the choice in the per-user registry value ``AppsUseLightTheme`` (0 = dark,
1 = light). ``winreg`` is imported lazily and only here, so the module imports everywhere. Any
error, a missing value or a non-Windows system gives ``"light"``. The reader is a parameter so
tests can fake the registry.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Literal

PERSONALIZE_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
APPS_USE_LIGHT_THEME = "AppsUseLightTheme"

AppMode = Literal["light", "dark"]
ModeReader = Callable[[], int | None]


def windows_app_mode(reader: ModeReader | None = None) -> AppMode:
    """``"dark"`` when Windows apps are set to dark, otherwise ``"light"``.

    ``reader`` returns the raw registry value (``None`` when it cannot be read); by default the
    registry is read. An error from the reader counts as "light".
    """
    read = _registry_value if reader is None else reader
    try:
        value = read()
    except OSError:
        return "light"
    return "dark" if value == 0 else "light"


def _registry_value() -> int | None:
    """The ``AppsUseLightTheme`` value, or ``None`` on non-Windows systems or when unreadable."""
    if sys.platform != "win32":
        return None
    try:
        import winreg  # noqa: PLC0415 - Windows only, so not importable at module level
    except ImportError:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PERSONALIZE_KEY) as key:
            value, _kind = winreg.QueryValueEx(key, APPS_USE_LIGHT_THEME)
    except OSError:
        return None
    return value if isinstance(value, int) else None
