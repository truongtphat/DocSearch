"""The status footer of the main window (M14-T06): the status bar, the hotkey hint, the file count
and the version label. Kept out of ``main_window`` so that window stays small.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from PySide6.QtWidgets import QLabel, QMainWindow

from docsearch.domain.models import CorpusCounts
from docsearch.gui.i18n import Catalog
from docsearch.gui.i18n.plural import pair_key
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.window_tabs import TAB_OVERVIEW
from docsearch.gui.widgets.about_label import AboutLabel
from docsearch.gui.widgets.status_bar import StatusBar


@dataclass(frozen=True)
class WindowFooter:
    """The widgets of the footer; the window keeps them under its own attribute names."""

    activity_bar: StatusBar
    hotkey: QLabel
    searched: QLabel
    about: AboutLabel


def build_footer(
    window: QMainWindow,
    shell: ShellViewModel,
    catalog: Catalog,
    *,
    on_overview: Callable[[], None],
) -> WindowFooter:
    """Add the footer widgets to the status bar of ``window``, left to right."""
    bar = StatusBar(shell, catalog, window, on_overview=on_overview)
    hotkey = QLabel(window)
    hotkey.setProperty("role", "muted")
    searched = QLabel(window)
    about = AboutLabel(catalog, window)
    status = window.statusBar()
    status.addWidget(bar, 1)
    status.addPermanentWidget(hotkey)
    status.addPermanentWidget(searched)
    status.addPermanentWidget(about)
    return WindowFooter(activity_bar=bar, hotkey=hotkey, searched=searched, about=about)


def redraw_hotkey(label: QLabel, catalog: Catalog, shortcut: str) -> None:
    """Show the hotkey hint with the shortcut in use; hidden when there is no shortcut."""
    label.setText(catalog.t("footer.hotkey", shortcut=shortcut) if shortcut else "")
    label.setVisible(bool(shortcut))


def redraw_searched(label: QLabel, catalog: Catalog, counts: CorpusCounts | None) -> None:
    """The file and page count of the index in the footer; empty while it is not known."""
    if counts is None:
        label.setText("")
        return
    label.setText(
        catalog.t(
            pair_key("status.searched", counts.files, counts.pages),
            files=f"{counts.files:,}",
            pages=f"{counts.pages:,}",
        )
    )


def overview_opener(
    show_tab: Callable[[str], None], pages: Mapping[str, object]
) -> Callable[[], None]:
    """The callback of the status sentence: open the Overview tab when the window has one."""

    def open_overview() -> None:
        if TAB_OVERVIEW in pages:
            show_tab(TAB_OVERVIEW)

    return open_overview
