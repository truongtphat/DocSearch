"""Tray icon, its menu, close-to-tray and the global hotkey (M5-T09). The Qt side of the tray.

``DesktopTray`` owns the ``QSystemTrayIcon`` (absent when the system has no tray: then nothing is
hidden and closing the window quits as before), the menu, the balloons (it is the ``Notifier``
of the tray view model) and the close-to-tray filter. The hotkey's native message reaches
:class:`NativeHotkeyFilter`, which only hands the raw message to the registrar in ``platform/``.
Pause, Resume and Update now go through the shell view model. Quit keeps the indexer running;
"Quit and stop indexing" stops it first.
"""

from __future__ import annotations

from typing import Any, Protocol

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QStatusBar, QSystemTrayIcon

from docsearch.gui.i18n import Catalog
from docsearch.gui.icons import state_icons
from docsearch.gui.viewmodels.activity_vm import status_line
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.viewmodels.tray_vm import TrayState, TrayViewModel
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.platform.hotkey import SEARCH_KEY, SEARCH_MODIFIERS, HotkeyRegistrar

NOTICE_MS = 5000
HOTKEY_TEXT = "Ctrl+Alt+F"
WINDOWS_MESSAGE_TYPES = (b"windows_generic_MSG", b"windows_dispatcher_MSG")
MENU_TEXT_KEYS: dict[str, str] = {
    "open": "tray.open",
    "update": "control.update_now",
    "quit": "tray.quit",
    "quit_stop": "tray.quit_stop",
}


class NativeHotkeyFilter(QAbstractNativeEventFilter):
    """Passes every Windows message to the registrar; the hotkey's own message runs its callback."""

    def __init__(self, registrar: HotkeyRegistrar) -> None:
        super().__init__()
        self._registrar = registrar

    def nativeEventFilter(  # noqa: N802 - Qt name
        self,
        eventType: Any,  # noqa: N803 - Qt parameter name
        message: Any,
    ) -> tuple[bool, int]:
        """Let the registrar decide whether ``message`` is the hotkey; never swallow others."""
        if bytes(eventType) not in WINDOWS_MESSAGE_TYPES:
            return False, 0
        return self._registrar.handle(int(message)), 0


class TrayWindow(Protocol):
    """What the tray does to the main window; ``MainWindow`` in the app, a host in the tests."""

    def show_search(self) -> None:
        """Show the Search tab with the cursor in the search box."""
        ...

    def isMinimized(self) -> bool:  # noqa: N802 - Qt name
        """True when the window is minimised."""
        ...

    def showNormal(self) -> None:  # noqa: N802 - Qt name
        """Restore a minimised window."""
        ...

    def show(self) -> None:
        """Show the window."""
        ...

    def raise_(self) -> None:
        """Bring the window to the front."""
        ...

    def activateWindow(self) -> None:  # noqa: N802 - Qt name
        """Give the window the focus."""
        ...

    def statusBar(self) -> QStatusBar:  # noqa: N802 - Qt name
        """The status bar, where the hotkey message is shown."""
        ...

    def hide(self) -> None:
        """Hide the window (close to tray)."""
        ...

    def close(self) -> bool:
        """Close the window."""
        ...

    def installEventFilter(self, arg: QObject, /) -> None:  # noqa: N802 - Qt name
        """Watch the window's events (close to tray)."""
        ...


class TrayShell(Protocol):
    """What the tray does to the indexer; ``ShellViewModel`` in the app."""

    @property
    def state(self) -> ShellState:
        """The status and daemon state, for the Pause or Resume label."""
        ...

    def pause_ocr(self) -> None:
        """Pause OCR."""
        ...

    def resume_ocr(self) -> None:
        """Resume OCR."""
        ...

    def update_now(self) -> None:
        """Start a pass now."""
        ...

    def stop_indexer(self) -> None:
        """Stop the indexer process."""
        ...


class DesktopTray(QObject):
    """The tray icon and menu, the close-to-tray rule and the hotkey, for one main window."""

    def __init__(
        self,
        window: TrayWindow,
        shell: TrayShell,
        catalog: Catalog,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._window: TrayWindow = window
        self._shell = shell
        self._catalog = catalog
        self._quitting = False
        self._icon: QSystemTrayIcon | None = None
        self._menu: QMenu | None = None
        self._actions: dict[str, QAction] = {}
        self._icons: dict[TrayState, QIcon] = {}
        self._shown: TrayState | None = None
        self._tray_vm: TrayViewModel | None = None
        self._timer: QTimer | None = None
        self._native_filter: NativeHotkeyFilter | None = None
        self._filter_app: QApplication | None = None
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
        """Register Ctrl+Alt+F for showing the window. A taken key is reported in the status bar."""
        if not registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, self.show_window):
            self._window.statusBar().showMessage(
                self._catalog.t("hotkey.taken", shortcut=HOTKEY_TEXT)
            )
            return False
        self.remove_hotkey()
        self._native_filter = NativeHotkeyFilter(registrar)
        self._filter_app = app
        app.installNativeEventFilter(self._native_filter)
        return True

    def remove_hotkey(self) -> None:
        """Take the native filter off the application.

        Qt keeps only a raw pointer to an installed filter, so a filter whose Python object is
        freed while still installed crashes the next ``processEvents`` (the intermittent abort of
        the GUI suite).
        """
        if self._native_filter is not None and self._filter_app is not None:
            self._filter_app.removeNativeEventFilter(self._native_filter)
        self._native_filter = None
        self._filter_app = None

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
