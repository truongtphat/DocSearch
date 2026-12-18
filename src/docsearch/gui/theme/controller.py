"""Theme controller (M14-T03): restyles the running app when the theme changes, without a restart.

``resolve_theme`` turns the ``theme`` setting into ``"light"`` or ``"dark"``; ``"system"`` asks the
app mode reader (Windows apps mode, passed in so tests fake it). :class:`ThemeController` sets the
active tokens, applies the palette, font and stylesheet, and repaints every widget so the
custom-painted ones (delegates, charts, tiles) follow. Values cached when a module is imported
(icons, delegate colours, the preview highlight) are not rebuilt; they keep the first theme.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from docsearch.gui.theme.apply import apply_theme
from docsearch.gui.theme.dark import DARK_TOKENS
from docsearch.gui.theme.fonts import FontFamilies
from docsearch.gui.theme.tokens import LIGHT_TOKENS, Tokens, set_active_tokens

ThemeName = Literal["light", "dark"]
AppModeReader = Callable[[], str]


def resolve_theme(setting: str, app_mode: AppModeReader) -> ThemeName:
    """The theme to show for ``setting``: ``system`` follows ``app_mode()``; unknown means light."""
    if setting == "dark":
        return "dark"
    if setting == "system":
        return "dark" if app_mode() == "dark" else "light"
    return "light"


def _tokens_for(name: ThemeName) -> Tokens:
    return DARK_TOKENS if name == "dark" else LIGHT_TOKENS


class ThemeController(QObject):
    """Owns the theme of one app: :attr:`current`, :meth:`set_mode`, and the ``changed`` signal.

    The first theme is applied in the constructor, so the app is styled once the controller exists.
    The controller is a child of ``app``, which keeps it alive.
    """

    changed = Signal(str)

    def __init__(
        self,
        app: QApplication,
        fonts: FontFamilies | None,
        setting: str,
        app_mode: AppModeReader,
    ) -> None:
        super().__init__(app)
        self._app = app
        self._fonts = fonts
        self._app_mode = app_mode
        self._current: ThemeName = resolve_theme(setting, app_mode)
        self._apply(self._current)

    @property
    def current(self) -> str:
        """The theme on screen: ``"light"`` or ``"dark"``."""
        return self._current

    def set_mode(self, setting: str) -> bool:
        """Switch to the theme ``setting`` resolves to; True when it changed (``changed`` fires)."""
        resolved = resolve_theme(setting, self._app_mode)
        if resolved == self._current:
            return False
        self._current = resolved
        self._apply(resolved)
        self.changed.emit(resolved)
        return True

    def _apply(self, name: ThemeName) -> None:
        tokens = _tokens_for(name)
        set_active_tokens(tokens)
        apply_theme(self._app, tokens, self._fonts)
        for widget in self._app.allWidgets():
            widget.update()
