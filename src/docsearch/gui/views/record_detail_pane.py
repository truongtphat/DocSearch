"""The detail pane of a record (M15-T23, shared by M15-T36): one record in full, its fields, and the
answers to the chosen field below. The Contracts screen and the PDF invoices use it.

A scroll area holds the header and the fields; the answer bar stays below: the chosen field's
name, Confirm, Correct, Reject and Undo, the correction line and the key hint. The chosen field is
kept while its record is shown; ``field_chosen`` reports every change of it (M15-T26). The pane
works for any view model with ``selected`` and the answers (:class:`AnswerSource`); its header,
texts and object names come from outside, so it holds no screen's words.

"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contract_views import FieldView
from docsearch.gui.views.answer_bar import AnswerBar
from docsearch.gui.views.contract_field_rows import FieldList, FieldRow, wrapping_label
from docsearch.gui.views.record_pane_draw import (
    build_rows,
    draw_answers,
    plain_scroll_area,
    scroll_down_to,
)
from docsearch.gui.views.record_pane_types import (
    AnswerSource,
    AnswerView,
    HeaderFactory,
    PaneNames,
    PaneTexts,
    field_of,
)
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.polish import set_properties


class RecordDetailPane[V: AnswerView](QWidget):
    """One record in full, its fields, and the answers to the chosen one below."""

    field_chosen = Signal(object)  # the key of the chosen field, or None; sent on change
    correction_opened = Signal()  # the correction line opened (the layout of the page may change)
    answer_sent = Signal()  # an answer is handed to the view model (a click, a key or a save)

    def __init__(
        self,
        vm: AnswerSource[V],
        catalog: Catalog,
        *,
        texts: PaneTexts,
        names: PaneNames,
        header_factory: HeaderFactory[V],
        open_file: Callable[[], None],
        show_in_folder: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._texts = texts
        self._names = names
        self._open_file = open_file
        self._show_in_folder = show_in_folder
        self._chosen: FieldKey | None = None
        self._shown_id: int | None = None
        self._submitted = False
        self._rows: dict[FieldKey, FieldRow] = {}
        self._scroll = plain_scroll_area(self)
        content = QWidget(self._scroll)
        self._hint = wrapping_label(content)
        set_properties(self._hint, {"role": "muted"})
        self._body = QWidget(content)
        self._build_body(self._body, header_factory)
        column = QVBoxLayout(content)
        column.addWidget(self._hint)
        column.addWidget(self._body)
        column.addStretch(1)
        self._scroll.setWidget(content)
        self._answers = AnswerBar(self._catalog, names=names.bar, texts=texts.bar, parent=self)
        self._keys_hint = QLabel(self)
        set_properties(self._keys_hint, {"role": "muted"})
        self._keys_hint.setWordWrap(True)
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.addWidget(self._scroll, 1)
        self._outer.addWidget(self._answers)
        self._outer.addWidget(self._keys_hint)
        self._connect()
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_body(self, body: QWidget, header_factory: HeaderFactory[V]) -> None:
        self.header = header_factory(self._catalog, body)
        self.open_file_button = self.header.open_file_button
        self.folder_button = self.header.folder_button
        self._list = FieldList(
            self._catalog,
            object_name=self._names.fields,
            a11y_key=self._texts.a11y_fields,
            parent=body,
        )
        self._fields = Card("", body)
        self._fields.body().addWidget(self._list)
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(TOKENS.gap)
        column.addWidget(self.header)
        column.addWidget(self._fields)

    def _connect(self) -> None:
        self.open_file_button.clicked.connect(lambda _checked=False: self._open_file())
        self.folder_button.clicked.connect(lambda _checked=False: self._show_in_folder())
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
        texts = self._texts
        self.setAccessibleName(catalog.t(texts.a11y_detail))
        self._list.apply_texts()
        self._fields.set_title(catalog.t(texts.label_fields))
        self._hint.setText(catalog.t(texts.detail_hint))
        self._keys_hint.setText(catalog.t(texts.keys_hint))
        self.header.apply_texts()
        self._answers.apply_texts()
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the selected record (from the view model) or the hint; the buttons follow it."""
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
            self._set_chosen(None)
            self._answers.close_correction()
            self._list.set_rows([])
            self._draw_answers(None)
            return
        if view.id != self._shown_id:
            self._shown_id = view.id
            self._set_chosen(None)
            self._answers.close_correction()
        self.header.show_view(view)
        self._draw_fields(view)
        self._settle_correction()

    def _draw_fields(self, view: V) -> None:
        if field_of(view.fields, self._chosen) is None and self._chosen is not None:
            self._set_chosen(None)
            self._answers.close_correction()
        rows = build_rows(self._vm, self._catalog, view.fields, self._chosen, self._choose)
        self._list.set_rows(rows)
        self._rows = {row.field.key: row for row in rows}
        self._draw_answers(field_of(view.fields, self._chosen))

    def _draw_answers(self, field: FieldView | None) -> None:
        draw_answers(
            self._answers, field, busy=self._vm.answering, texts=self._texts, catalog=self._catalog
        )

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
        """The key of the chosen field, or None."""
        return self._chosen

    def _set_chosen(self, key: FieldKey | None) -> None:
        """Mark ``key`` as the chosen field (or none), and tell the page when that changed."""
        if key != self._chosen:
            self._chosen = key
            self.field_chosen.emit(key)

    def _choose(self, key: FieldKey) -> None:
        """Choose ``key`` (a click or a key): the row is marked, shown, and the list has focus."""
        self._list.setFocus()
        if key == self._chosen:
            return
        self._answers.close_correction()
        self._set_chosen(key)
        for item in self._list.rows():
            item.set_chosen(item.field.key == key)
        view = self._vm.selected
        self._draw_answers(None if view is None else field_of(view.fields, key))
        scroll_down_to(self._scroll, self._rows.get(key))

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
        """Run an answer for the chosen field, if its button is enabled now.

        The field list takes the focus first: a disabled button would hand it to another part.
        """
        if self._chosen is None or not self._answers.is_enabled_answer(name):
            return
        self._list.setFocus()
        self.answer_sent.emit()
        action(self._chosen)

    def _open_correction(self) -> None:
        view = self._vm.selected
        field = None if view is None else field_of(view.fields, self._chosen)
        if field is None or not self._answers.is_enabled_answer("correct"):
            return
        value = "" if field.value == self._catalog.t("contracts.none") else field.value
        self._answers.open_correction(value)
        self._bring_chosen_into_view()
        self.correction_opened.emit()

    def _bring_chosen_into_view(self) -> None:
        """Once the layout has settled after the line opens, the chosen row is shown again."""
        row = self._rows.get(self._chosen) if self._chosen is not None else None
        if row is None:
            return
        self._outer.activate()
        scroll_down_to(self._scroll, row)

    def _save_correction(self, text: str) -> None:
        if self._chosen is None or not self._answers.is_enabled_answer("correct"):
            return
        self._submitted = True
        self.answer_sent.emit()
        self._vm.correct(self._chosen, text)
        self._settle_correction()
