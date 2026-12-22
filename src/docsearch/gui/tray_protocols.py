"""What the tray asks of the main window and of the indexer (M5-T09, moved in M14-T12).

:class:`TrayWindow` is ``MainWindow`` in the app and a host in the tests; :class:`TrayShell` is the
shell view model. Both are protocols, so :mod:`docsearch.gui.tray` needs no concrete class.
"""

from __future__ import annotations

from typing import Protocol

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QStatusBar

from docsearch.gui.viewmodels.shell_vm import ShellState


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

    def showMinimized(self) -> None:  # noqa: N802 - Qt name
        """Minimise the window when there is no tray to hide it to."""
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
