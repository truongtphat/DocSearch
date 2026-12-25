"""The message line of the Invoices page (M15-T36): an error or a notice of the view model, shown
until the user acts. A message the user dismissed is not shown again; the notice of an answer sent
is shown every time, even when it equals the message dismissed before. Views hold no rule."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.widgets.polish import set_properties

Message = tuple[str | None, str | None, int]


class PageMessage:
    """Draws the view model's error or notice in ``label``, unless the user dismissed it."""

    def __init__(self, label: QLabel, vm: InvoicesViewModel, catalog: Catalog) -> None:
        self._label = label
        self._vm = vm
        self._catalog = catalog
        self._dismissed: Message | None = None

    def draw(self) -> None:
        """Show the current error or notice, or hide the line when there is none to show."""
        has_text = self._vm.error is not None or self._vm.notice is not None
        if not has_text or self._current() == self._dismissed:
            self._label.setVisible(False)
            return
        error = self._vm.error
        if error is not None:
            set_properties(self._label, {"role": "error"})
            self._label.setText(self._catalog.t(error))
        else:
            set_properties(self._label, {"role": "notice"})
            notice = self._vm.notice or ""
            self._label.setText(self._catalog.t(notice, count=self._vm.notice_count))
        self._label.setVisible(True)

    def dismiss(self) -> None:
        """A user action clears the message on screen."""
        self._dismissed = self._current()

    def forget(self) -> None:
        """An answer or an export is sent: its result shows, whatever it says."""
        self._dismissed = None

    def _current(self) -> Message:
        return (self._vm.notice, self._vm.error, self._vm.notice_count)
