"""The language switch of the top bar: a segmented ``VI | EN`` toggle (M14-T05).

One checkable chip per language of the catalog; the chip of the language in use is checked and
its code is shown upper-cased. A click switches the catalog's language at once. A change made
elsewhere re-checks the right chip without sending a click back to the catalog.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.widgets.chips import ChipGroup, FilterChip

TIP_KEY = "topbar.language_tip"


class LanguageToggle(QWidget):
    """``VI | EN`` as a row of exclusive chips, one per language."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        codes = [code for code, _name in catalog.available()]
        self._group = ChipGroup([(code, code.upper()) for code in codes], parent=self)
        self._chips: dict[str, FilterChip] = {
            chip.label.lower(): chip for chip in self._group.findChildren(FilterChip)
        }
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._group)
        self._group.selection_changed.connect(self._on_selected)
        unsubscribe = catalog.subscribe(self._apply_texts)
        self.destroyed.connect(lambda _obj=None: unsubscribe())
        self._apply_texts()

    def button(self, code: str) -> FilterChip:
        """The chip of the language ``code``; tests click it."""
        return self._chips[code]

    def _on_selected(self, keys: tuple[str, ...]) -> None:
        if keys:
            self._catalog.set_language(keys[0])

    def _apply_texts(self) -> None:
        """Check the chip of the language in use and set the tooltip (no click is sent)."""
        self._group.select([self._catalog.language])
        tip = self._catalog.t(TIP_KEY)
        self.setToolTip(tip)
        for chip in self._chips.values():
            chip.setToolTip(tip)
