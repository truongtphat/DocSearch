"""Tray icon, its menu, close-to-tray and the global hotkey (M5-T09). The Qt side of the tray.

``DesktopTray`` owns the ``QSystemTrayIcon`` (absent when the system has no tray: then nothing is
hidden and closing the window quits as before), the menu, the balloons (it is the ``Notifier``
of the tray view model) and the close-to-tray filter. The hotkey's native message reaches
:class:`NativeHotkeyFilter`, which only hands the raw message to the registrar in ``platform/``.
Pause, Resume and Update now go through the shell view model. Quit keeps the indexer running;
"Quit and stop indexing" stops it first.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from docsearch.config.settings import DEFAULT_HOTKEY
from docsearch.gui.i18n import Catalog
from docsearch.gui.icons import state_icons
from docsearch.gui.object_names import TRAY_ACTION_NAMES
from docsearch.gui.tray_hotkey import (
    NativeHotkeyFilter,  # noqa: F401 - re-exported (M14-T12)
    TrayHotkey,
)
from docsearch.gui.tray_protocols import TrayShell, TrayWindow
from docsearch.gui.viewmodels.activity_vm import status_line
from docsearch.gui.viewmodels.tray_vm import TrayState, TrayViewModel
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.platform.hotkey import HotkeyRegistrar

NOTICE_MS = 5000
HOTKEY_TEXT = DEFAULT_HOTKEY  # the default shortcut; the saved setting replaces it (M14-T12)
MENU_TEXT_KEYS: dict[str, str] = {
    "open": "tray.open",
    "update": "control.update_now",
    "quit": "tray.quit",
    "quit_stop": "tray.quit_stop",
}


class DesktopTray(QObject):
    """The tray icon and menu, the close-to-tray rule and the hotkey, for one main window."""

    def __init__(
        self,
        window: TrayWindow,
        shell: TrayShell,
        catalog: Catalog,
        parent: QObject | None = None,
        hotkey_text: Callable[[], str] = lambda: HOTKEY_TEXT,
    ) -> None:
        super().__init__(parent)
        self._window: TrayWindow = window
        self._shell = shell
        self._catalog = catalog
        self._hotkey_text = hotkey_text
        self._hotkey: TrayHotkey | None = None
        self._quitting = False
        self._icon: QSystemTrayIcon | None = None
        self._menu: QMenu | None = None
        self._actions: dict[str, QAction] = {}
        self._icons: dict[TrayState, QIcon] = {}
        self._shown: TrayState | None = None
        self._tray_vm: TrayViewModel | None = None
        self._timer: QTimer | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._build_icon()
        catalog.subscribe(self._apply_texts)

    @property
    def available(self) -> bool:
        """True when the system has a tray and the icon is shown."""
        return self._icon is not None

    # --- wiring ----------------------------------------------------------------------------
    def follow(self, tray_vm: TrayViewModel) -> None:
        """Draw the state and tooltip of ``tray_vm`` and read it once a second."""
        self._tray_vm = tray_vm
        tray_vm.subscribe(self._redraw)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(tray_vm.poll)
        self._timer.start()
        tray_vm.poll()
        self._redraw()

    def install_hotkey(self, registrar: HotkeyRegistrar, app: QApplication) -> bool:
        """Register the saved shortcut for showing the window. A taken one is reported once."""
        self.remove_hotkey()
        self._hotkey = TrayHotkey(registrar, app, self.show_window, self._report_taken)
        return self._hotkey.set(self._hotkey_text())

    def active_hotkey(self) -> str:
        """The text of the shortcut registered now; empty when none is."""
        spec = self._hotkey.spec if self._hotkey is not None else None
        return spec.text if spec is not None else ""

    def hide_window(self) -> None:
        """Esc with the search box empty (M14-T12): hide to the tray, or minimise without one."""
        if self.available:
            self._window.hide()
        else:
            self._window.showMinimized()

    def set_hotkey(self, text: str) -> bool:
        """Change the shortcut at once: unregister the old, register the new, or restore the old.

        False when the new text is invalid or taken, or when no shortcut was installed yet.
        """
        if self._hotkey is None:
            return False
        return self._hotkey.set(text)

    def remove_hotkey(self) -> None:
        """Unregister the shortcut and take the native filter off the application.

        Qt keeps only a raw pointer to an installed filter, so a filter whose Python object is
        freed while still installed crashes the next ``processEvents`` (the intermittent abort of
        the GUI suite).
        """
        if self._hotkey is not None:
            self._hotkey.remove()
        self._hotkey = None

    def _report_taken(self, text: str) -> None:
        self._window.statusBar().showMessage(self._catalog.t("hotkey.taken", shortcut=text))

    def notify(self, title: str, body: str) -> None:
        """The ``Notifier`` of the tray view model: a balloon from the icon, if there is one."""
        if self._icon is not None:
            self._icon.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, NOTICE_MS)

    def show_window(self) -> None:
        """Bring the main window forward on the Search tab (tray click, menu, hotkey)."""
        if self._window.isMinimized():
            self._window.showNormal()
        else:
            self._window.show()
        self._window.show_search()
        self._window.raise_()
        self._window.activateWindow()

    def quit_app(self, stop_indexer: bool) -> None:
        """Close the window for real and quit. The indexer stops only when asked to."""
        if stop_indexer:
            self._shell.stop_indexer()
        self._quitting = True
        self.remove_hotkey()
        self._window.close()
        QApplication.quit()

    # --- close to tray -----------------------------------------------------------------------
    def _is_window(self, obj: object) -> bool:
        """True for the main window itself (the tray's window is a protocol, not a QObject)."""
        return obj is self._window

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt name
        """Closing the window hides it to the tray while the tray exists and no quit is asked."""
        if (
            self._is_window(watched)
            and event.type() == QEvent.Type.Close
            and self.available
            and not self._quitting
        ):
            event.ignore()
            self._window.hide()
            return True
        return super().eventFilter(watched, event)

    # --- icon and menu -----------------------------------------------------------------------
    def _build_icon(self) -> None:
        self._icons = state_icons()
        menu = QMenu()
        for name in ("open", "pause", "update"):
            self._actions[name] = menu.addAction("")
        menu.addSeparator()
        for name in ("quit", "quit_stop"):
            self._actions[name] = menu.addAction("")
        self._actions["open"].triggered.connect(self.show_window)
        self._actions["pause"].triggered.connect(self._toggle_pause)
        self._actions["update"].triggered.connect(self._shell.update_now)
        self._actions["quit"].triggered.connect(lambda: self.quit_app(stop_indexer=False))
        self._actions["quit_stop"].triggered.connect(lambda: self.quit_app(stop_indexer=True))
        for name, action in self._actions.items():
            action.setObjectName(TRAY_ACTION_NAMES[name])
        menu.aboutToShow.connect(self._refresh_menu)
        icon = QSystemTrayIcon(self)
        icon.setContextMenu(menu)
        icon.activated.connect(self._on_activated)
        self._menu = menu
        self._icon = icon
        QApplication.setQuitOnLastWindowClosed(False)
        self._window.installEventFilter(self)
        self._apply_texts()
        icon.setIcon(self._icons[TrayState.IDLE])
        icon.show()

    def _apply_texts(self) -> None:
        if not self._actions:
            return
        for name, key in MENU_TEXT_KEYS.items():
            self._actions[name].setText(self._catalog.t(key))
        self._refresh_menu()

    def _refresh_menu(self) -> None:
        """Pause or Resume, as the status bar offers them right now."""
        if "pause" not in self._actions:
            return
        line = status_line(self._shell.state.status, self._shell.state.daemon, self._catalog)
        pause = self._actions["pause"]
        pause.setText(self._catalog.t("control.resume" if line.paused else "control.pause"))
        pause.setEnabled(line.can_pause)

    def _toggle_pause(self) -> None:
        line = status_line(self._shell.state.status, self._shell.state.daemon, self._catalog)
        if line.paused:
            self._shell.resume_ocr()
        else:
            self._shell.pause_ocr()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def _redraw(self) -> None:
        if self._icon is None or self._tray_vm is None:
            return
        state = self._tray_vm.state
        if state is not self._shown:
            self._icon.setIcon(self._icons[state])
            self._shown = state
        self._icon.setToolTip(self._tray_vm.tooltip)
