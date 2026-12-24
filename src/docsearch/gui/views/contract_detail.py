"""The detail pane of the Contracts screen (M15-T23): one contract in full, from the view model.

The pane has two parts. Above, a scroll area holds the header card (``contract_header``: title,
file, source, buttons, copies) and the fields card with the field list. Below, outside the scroll
area and always visible while a contract is shown, the answer bar: the name of the chosen field,
the buttons Confirm, Correct, Reject and Undo, the correction line and the key hint. Nothing chosen
says so in the bar. The chosen field is kept while the contract is shown; it is dropped when another
contract is selected or the field is gone. After an answer the same field stays chosen and the
scroll position stays; the next field to check is never chosen by itself.

Keys, only while the field list has the focus: Up and Down choose a field; C confirms, E corrects,
R rejects and U undoes the chosen field. A correction line opens with the value in use; Enter saves
it (the view model refuses or accepts it), Esc closes it. A refusal is shown at its field. After a
saved answer or an Esc the focus goes to the field list, unless the person has gone on elsewhere.
Every visible text comes from the catalog; the rule for each answer is in the view model.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QApplication, QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contract_views import ContractDetailView, FieldView
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.contract_answer_bar import ContractAnswerBar
from docsearch.gui.views.contract_field_rows import (
    FieldList,
    FieldRow,
    field_name,
    wrapping_label,
)
from docsearch.gui.views.contract_header import ContractHeader
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.polish import set_properties


def _field_of(view: ContractDetailView | None, key: FieldKey | None) -> FieldView | None:
    if view is None or key is None:
        return None
    return next((field for field in view.fields if field.key == key), None)


class ContractDetailPane(QWidget):
    """The selected contract in full, its fields, and the answers to the chosen one below."""

    def __init__(
        self, vm: ContractsViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._chosen: FieldKey | None = None
        self._shown_id: int | None = None
        self._submitted = False
        self._rows: dict[FieldKey, FieldRow] = {}
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(self._scroll)
        self._hint = wrapping_label(content)
        set_properties(self._hint, {"role": "muted"})
        self._body = QWidget(content)
        self._build_body(self._body)
        column = QVBoxLayout(content)
        column.addWidget(self._hint)
        column.addWidget(self._body)
        column.addStretch(1)
        self._scroll.setWidget(content)
        self._answers = ContractAnswerBar(self._catalog, self)
        self._keys_hint = QLabel(self)
        set_properties(self._keys_hint, {"role": "muted"})
        self._keys_hint.setWordWrap(True)
        self._outer = QVBoxLayout(self)
        outer = self._outer
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._scroll, 1)
        outer.addWidget(self._answers)
        outer.addWidget(self._keys_hint)
        self._connect()
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_body(self, body: QWidget) -> None:
        self.header = ContractHeader(self._catalog, body)
        self.open_file_button = self.header.open_file_button
        self.folder_button = self.header.folder_button
        self._list = FieldList(self._catalog, body)
        self._fields = Card("", body)
        self._fields.body().addWidget(self._list)
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(TOKENS.gap)
        column.addWidget(self.header)
        column.addWidget(self._fields)

    def _connect(self) -> None:
        self.open_file_button.clicked.connect(lambda _checked=False: self._vm.open_file())
        self.folder_button.clicked.connect(lambda _checked=False: self._vm.show_in_folder())
        self._list.move_requested.connect(self._move)
        self._list.answer_requested.connect(self._on_answer_key)
        self._answers.confirm_requested.connect(lambda: self._act("confirm", self._vm.confirm))
        self._answers.reject_requested.connect(lambda: self._act("reject", self._vm.reject))
        self._answers.undo_requested.connect(lambda: self._act("undo", self._vm.undo))
        self._answers.correction_open_requested.connect(self._open_correction)
        self._answers.correct_requested.connect(self._save_correction)
        self._answers.correction_closed.connect(self._list.setFocus)

    def focus_chain(self) -> list[QWidget]:
        """The keyboard order of the pane: the file buttons, the field list, the answers."""
        return [
            self.open_file_button,
            self.folder_button,
            self._list,
            *self._answers.focus_chain(),
        ]

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the accessible names, the hint, the heading and the key hint; then draw."""
        catalog = self._catalog
        self.setAccessibleName(catalog.t("contracts.a11y_detail"))
        self._list.apply_texts()
        self._fields.set_title(catalog.t("contracts.label_fields"))
        self._hint.setText(catalog.t("contracts.detail_hint"))
        self._keys_hint.setText(catalog.t("contracts.keys_hint"))
        self.header.apply_texts()
        self._answers.apply_texts()
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the selected contract (from the view model) or the hint; the buttons follow it."""
        view = self._vm.selected
        shown = view is not None
        self._hint.setVisible(not shown)
        self._body.setVisible(shown)
        self._answers.setVisible(shown)
        self._keys_hint.setVisible(shown)
        self.open_file_button.setEnabled(shown)
        self.folder_button.setEnabled(shown)
        if view is None:
            self._shown_id = None
            self._chosen = None
            self._answers.close_correction()
            self._list.set_rows([])
            self._draw_answers(None)
            return
        if view.id != self._shown_id:
            self._shown_id = view.id
            self._chosen = None
            self._answers.close_correction()
        self.header.show_contract(view)
        self._draw_fields(view)
        self._settle_correction()

    def _draw_fields(self, view: ContractDetailView) -> None:
        if _field_of(view, self._chosen) is None and self._chosen is not None:
            self._chosen = None
            self._answers.close_correction()
        rows = [
            FieldRow(
                field,
                self._catalog,
                chosen=field.key == self._chosen,
                error=self._error_of(field.key),
                on_choose=self._choose,
            )
            for field in view.fields
        ]
        self._list.set_rows(rows)
        self._rows = {row.field.key: row for row in rows}
        self._draw_answers(_field_of(view, self._chosen))

    def _error_of(self, key: FieldKey) -> str | None:
        """The refusal of the last answer, at the field it was about."""
        if self._vm.answer_error is None or self._vm.answer_error_key != key:
            return None
        return self._catalog.t(self._vm.answer_error)

    def _draw_answers(self, field: FieldView | None) -> None:
        catalog = self._catalog
        self._answers.set_busy(self._vm.answering)
        self._answers.set_allowed(
            confirm=field is not None and field.can_confirm,
            correct=field is not None,
            reject=field is not None and field.can_reject,
            undo=field is not None and field.can_undo,
        )
        if field is None:
            self._answers.set_title(catalog.t("contracts.bar_none"))
        else:
            name = field_name(catalog, field)
            self._answers.set_title(catalog.t("contracts.bar_chosen", field=name))

    def _settle_correction(self) -> None:
        """A correction that was sent and has finished: the line closes when it was saved."""
        if not self._submitted or self._vm.answering:
            return
        self._submitted = False
        if self._vm.answer_error_key is None:
            self._close_saved_correction()

    def _close_saved_correction(self) -> None:
        """Close the line after a save; the focus goes to the list unless it is outside the pane."""
        focus = QApplication.focusWidget()
        inside = focus is None or self.isAncestorOf(focus)
        self._answers.close_correction()
        if inside:
            self._list.setFocus()

    # --- choice and keys -------------------------------------------------------------------
    def field_rows(self) -> list[FieldRow]:
        """The field rows as they are shown now, in the order of the fields."""
        return self._list.rows()

    def chosen_field(self) -> FieldKey | None:
        """The key of the chosen field, or None; the page reads it to show the passage (M15-T24)."""
        return self._chosen

    def _choose(self, key: FieldKey) -> None:
        """Choose ``key`` (a click or a key): the row is marked, shown, and the list has focus."""
        self._list.setFocus()
        if key == self._chosen:
            return
        self._answers.close_correction()
        self._chosen = key
        for item in self._list.rows():
            item.set_chosen(item.field.key == key)
        self._draw_answers(_field_of(self._vm.selected, key))
        target = self._rows.get(key)
        if target is not None:
            self._scroll.ensureWidgetVisible(target)

    def _move(self, delta: int) -> None:
        view = self._vm.selected
        if view is None or not view.fields:
            return
        keys = [field.key for field in view.fields]
        if self._chosen not in keys:
            target = keys[0]
        else:
            position = keys.index(self._chosen) + delta
            target = keys[min(max(position, 0), len(keys) - 1)]
        self._choose(target)

    def _on_answer_key(self, letter: str) -> None:
        if letter == "E":
            self._open_correction()
            return
        actions: dict[str, tuple[str, Callable[[FieldKey], None]]] = {
            "C": ("confirm", self._vm.confirm),
            "R": ("reject", self._vm.reject),
            "U": ("undo", self._vm.undo),
        }
        name, action = actions[letter]
        self._act(name, action)

    def _act(self, name: str, action: Callable[[FieldKey], None]) -> None:
        """Run an answer for the chosen field, when the button of it is enabled now.

        The field list takes the focus first: the button is disabled while the answer runs, and a
        disabled button would hand the focus to another part of the window.
        """
        if self._chosen is None or not self._answers.is_enabled_answer(name):
            return
        self._list.setFocus()
        action(self._chosen)

    def _open_correction(self) -> None:
        field = _field_of(self._vm.selected, self._chosen)
        if field is None or not self._answers.is_enabled_answer("correct"):
            return
        value = "" if field.value == self._catalog.t("contracts.none") else field.value
        self._answers.open_correction(value)
        self._bring_chosen_into_view()

    def _bring_chosen_into_view(self) -> None:
        """Opening the line makes the scroll area smaller: once the layout has settled, the chosen
        row is shown again, so it is never cut off by the line."""
        row = self._rows.get(self._chosen) if self._chosen is not None else None
        if row is None:
            return
        self._outer.activate()
        self._scroll.ensureWidgetVisible(row)

    def _save_correction(self, text: str) -> None:
        if self._chosen is None or not self._answers.is_enabled_answer("correct"):
            return
        self._submitted = True
        self._vm.correct(self._chosen, text)
        self._settle_correction()
