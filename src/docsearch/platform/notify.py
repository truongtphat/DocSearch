"""Desktop notifications (M5-T09): the protocol the view models use, and a silent stand-in.

The real notifier shows a balloon from the tray icon (``QSystemTrayIcon.showMessage`` in
``gui/tray.py``), so this module needs no new dependency. Callers pass file counts and short
wording only, never document text. Whether notifications are wanted at all is decided by the
view model from the settings, not here.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Notifier(Protocol):
    """Shows one notification with a title and a short body."""

    def notify(self, title: str, body: str) -> None:
        """Show ``title`` and ``body``. Must not raise when the system cannot show it."""
        ...


class NullNotifier:
    """Shows nothing. Used when the tray is missing and in tests that need no pop-up."""

    def notify(self, title: str, body: str) -> None:
        """Drop the notification."""
