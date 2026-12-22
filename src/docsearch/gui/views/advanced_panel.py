"""The Advanced panel of the search tab (M11-T14, D-080, D-084): every search option, drawn from
the view model. A user change calls the view model's setter and then runs the search; showing the
state (:meth:`AdvancedPanel.redraw`) runs nothing. The panel holds no rule: what is allowed comes
from ``search.disabled``. Every visible text comes from the catalog.

Line 1: match, spelling, and Reset all. Line 2: sort, period and dates. Line 3: file types and
folder.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.enums import FileKind
from docsearch.gui import object_names as names
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.search_options import Disabled
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.type_counts import WORD_KINDS, panel_kinds
from docsearch.gui.views.advanced_rows import (
    GROUP_GAP_PX,
    MATCH_CHARS,
    MATCH_ORDER,
    PERIOD_CHARS,
    PERIOD_ORDER,
    SORT_CHARS,
    SORT_ORDER,
    add_all,
    apply_match_items,
    combo_box,
    date_box,
    day_of,
    muted_label,
    period_key,
    show_day,
    signals_blocked,
)
from docsearch.search.query import SearchMode

# Narrowest the folder label is kept; a longer path is clipped, not allowed to widen the window.
FOLDER_LABEL_MIN_PX = 160
PERIOD_ANY_INDEX = 0  # the first item of the period box: no quick period


class AdvancedPanel(QWidget):
    """The search options as controls: three lines, drawn from the view model."""

    def __init__(
        self,
        search: SearchViewModel,
        catalog: Catalog,
        host: QMainWindow,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(names.ADVANCED_PANEL)
        # Keep a strong reference to the view model; the folder dialog belongs to the host.
        self._search = search
        self._catalog = catalog
        self._host = host
        self._match_model = QStandardItemModel(self)
        self._build_widgets()
        self._build_rows()
        catalog.subscribe(self.apply_texts)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self.match_label = muted_label(self)
        self.match_box = names.named(
            combo_box(self, len(MATCH_ORDER), MATCH_CHARS, self._match_model), names.ADVANCED_MATCH
        )
        self.match_box.currentIndexChanged.connect(self._on_match_changed)
        self.accents = names.named(QCheckBox(self), names.ADVANCED_ACCENTS)
        self.accents.toggled.connect(self._on_accents_toggled)
        self.fuzzy = names.named(QCheckBox(self), names.ADVANCED_TYPOS)
        self.fuzzy.toggled.connect(self._on_fuzzy_toggled)
        self.sort_label = muted_label(self)
        self.sort_box = names.named(
            combo_box(self, len(SORT_ORDER), SORT_CHARS), names.ADVANCED_SORT
        )
        self.sort_box.currentIndexChanged.connect(self._on_sort_changed)
        self.date_label = muted_label(self)
        self.period_box = names.named(
            combo_box(self, len(PERIOD_ORDER) + 1, PERIOD_CHARS), names.ADVANCED_PERIOD
        )
        self.period_box.currentIndexChanged.connect(self._on_period_changed)
        self.from_label = muted_label(self)
        self.from_box = names.named(date_box(self), names.ADVANCED_FROM)
        self.from_box.dateChanged.connect(self._on_dates_changed)
        self.to_label = muted_label(self)
        self.to_box = names.named(date_box(self), names.ADVANCED_TO)
        self.to_box.dateChanged.connect(self._on_dates_changed)
        self.pdf = names.named(QCheckBox(self), names.ADVANCED_PDF)
        self.pdf.toggled.connect(self._on_types_changed)
        self.word = names.named(QCheckBox(self), names.ADVANCED_WORD)
        self.word.toggled.connect(self._on_types_changed)
        self.folder_label = muted_label(self)
        # A long folder path must not widen the window: the label keeps this much width and
        # clips the rest (the full text is in its tooltip).
        self.folder_label.setMinimumWidth(FOLDER_LABEL_MIN_PX)
        self.folder_button = names.named(QPushButton(self), names.ADVANCED_FOLDER)
        self.folder_button.clicked.connect(self._choose_folder)
        self.folder_clear = QPushButton(self)
        self.folder_clear.clicked.connect(self._clear_folder)
        self.reset = names.named(QPushButton(self), names.ADVANCED_RESET)
        self.reset.clicked.connect(self._reset_all)

    def _build_rows(self) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        # Three lines, not two: at the theme's font the two-line layout is 1480 px wide (M11-T14).
        first = QHBoxLayout()
        add_all(
            first,
            (self.match_label, self.match_box, self.accents, self.fuzzy),
        )
        first.addStretch(1)
        first.addWidget(self.reset)
        second = QHBoxLayout()
        add_all(second, (self.sort_label, self.sort_box))
        second.addSpacing(GROUP_GAP_PX)  # the sort box and the dates are two groups
        add_all(
            second,
            (
                self.date_label,
                self.period_box,
                self.from_label,
                self.from_box,
                self.to_label,
                self.to_box,
            ),
        )
        second.addStretch(1)
        third = QHBoxLayout()
        add_all(
            third,
            (self.pdf, self.word, self.folder_label, self.folder_button, self.folder_clear),
        )
        third.addStretch(1)
        for line in (first, second, third):
            column.addLayout(line)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the labels, the combo items and the buttons in the catalog's language."""
        translate = self._catalog.t
        self.match_label.setText(translate("advanced.match_label"))
        self.sort_label.setText(translate("advanced.sort_label"))
        self.date_label.setText(translate("advanced.date_label"))
        self.accents.setText(translate("advanced.accents"))
        self.fuzzy.setText(translate("fuzzy.label"))
        self._set_items(self.match_box, [f"advanced.match_{m.value}" for m in MATCH_ORDER])
        self._set_items(self.sort_box, [f"advanced.sort_{s.value}" for s in SORT_ORDER])
        periods = ["advanced.period_any", *(period_key(period) for period in PERIOD_ORDER)]
        self._set_items(self.period_box, periods)
        self.from_label.setText(translate("filter.date_from"))
        self.to_label.setText(translate("filter.date_to"))
        for box in (self.from_box, self.to_box):
            box.setSpecialValueText(translate("filter.date_any"))
        self.pdf.setText(translate("kind.pdf"))
        self.word.setText(translate("kind.docx"))
        self.folder_button.setText(translate("filter.folder_choose"))
        self.folder_clear.setText(translate("filter.folder_clear"))
        self.reset.setText(translate("advanced.reset"))
        self.redraw()

    def _set_items(self, box: QComboBox, keys: list[str]) -> None:
        for index, key in enumerate(keys):
            box.setItemText(index, self._catalog.t(key))

    # --- user input ------------------------------------------------------------------------
    def _run_now(self) -> None:
        self._search.run()

    def _on_match_changed(self, index: int) -> None:
        self._search.set_match(MATCH_ORDER[index])
        self._run_now()

    def _on_accents_toggled(self, checked: bool) -> None:
        self._search.set_accents(checked)
        self._run_now()

    def _on_fuzzy_toggled(self, checked: bool) -> None:
        self._search.set_fuzzy(checked)
        self._run_now()

    def _on_sort_changed(self, index: int) -> None:
        self._search.set_sort(SORT_ORDER[index])
        self._run_now()

    def _on_period_changed(self, index: int) -> None:
        """A quick period sets the dates; the first item means no period."""
        period = None if index == PERIOD_ANY_INDEX else PERIOD_ORDER[index - 1]
        self._search.set_period(period)
        self._run_now()

    def _on_dates_changed(self) -> None:
        """Typed dates replace a quick period (the view model clears it)."""
        self._search.set_dates(day_of(self.from_box), day_of(self.to_box))
        self._run_now()

    def _on_types_changed(self) -> None:
        """The PDF and Word boxes; a kind chosen by the header's chips (Excel) is kept."""
        kinds = panel_kinds(
            self._search.types, pdf=self.pdf.isChecked(), word=self.word.isChecked()
        )
        self._search.set_types(kinds)
        self._run_now()

    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self._host, self._catalog.t("filter.folder_dialog")
        )
        if chosen:
            self._search.set_folder(Path(chosen))
            self._run_now()

    def _clear_folder(self) -> None:
        self._search.set_folder(None)
        self._run_now()

    def _reset_all(self) -> None:
        """Every option back to its default; the query and the grouping stay."""
        self._search.reset_all()
        self._run_now()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the view model's options and the controls that are not allowed now.

        Showing them starts no search: the signals of the controls it sets are blocked.
        """
        disabled = self._search.disabled
        with signals_blocked(
            self.match_box,
            self.accents,
            self.fuzzy,
            self.sort_box,
            self.period_box,
            self.from_box,
            self.to_box,
            self.pdf,
            self.word,
        ):
            self._draw_options()
        self.folder_label.setText(self._folder_text())
        self.folder_label.setToolTip(self._folder_text())
        self._draw_disabled(disabled)

    def _draw_options(self) -> None:
        search = self._search
        kinds = search.types
        self.pdf.setChecked(FileKind.PDF in kinds)
        self.word.setChecked(bool(kinds & WORD_KINDS))
        self.accents.setChecked(search.mode is SearchMode.EXACT)
        self.fuzzy.setChecked(search.fuzzy)
        self.match_box.setCurrentIndex(MATCH_ORDER.index(search.match))
        self.sort_box.setCurrentIndex(SORT_ORDER.index(search.sort))
        period = search.period
        self.period_box.setCurrentIndex(
            PERIOD_ANY_INDEX if period is None else PERIOD_ORDER.index(period) + 1
        )
        show_day(self.from_box, search.date_from)
        show_day(self.to_box, search.date_to)

    def _draw_disabled(self, state: Disabled) -> None:
        self._set_checkbox_state(self.accents, state.accents, "")
        self._set_checkbox_state(self.fuzzy, state.ocr_typos, self._catalog.t("fuzzy.tip"))
        apply_match_items(self._match_model, state.matches, self._catalog.t)

    def _set_checkbox_state(self, box: QCheckBox, key: str | None, enabled_tip: str) -> None:
        """Enabled when ``key`` is None; a disabled box shows the tooltip of its reason."""
        box.setEnabled(key is None)
        box.setToolTip(enabled_tip if key is None else self._catalog.t(key))

    def _folder_text(self) -> str:
        folder = self._search.folder
        label = self._catalog.t("filter.folder")
        if folder is None:
            return f"{label}: {self._catalog.t('filter.folder_any')}"
        return f"{label}: {folder}"
