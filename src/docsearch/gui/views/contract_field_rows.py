"""One field of a contract in the detail list, and the list that holds them (M15-T23).

A row shows the field's name (a party field with its number: "Party 1 - name"), the value in use, a
pill for its state (the text says the state; the colour only repeats it), the page, the passage as
written, the reasons, what DocSearch read when a person changed or rejected the value, and the
refusal of the last answer when it was about this field. A click chooses the row. The list takes
the keys: Up and Down move the choice, C, E, R and U give the four answers. The list never reads a
value; the detail pane (``contract_detail``) decides what a key does.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import named
from docsearch.gui.theme.tokens import active_tokens
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contract_views import FieldView
from docsearch.gui.widgets.pill import StatusPill, Tone
from docsearch.gui.widgets.polish import set_properties

FIELD_ROW_NAME: Final = "FieldRow"
ROW_SPACING_PX: Final = 2
ROW_MARGIN_PX: Final = 6
CHOSEN_BORDER_PX: Final = 3
ANSWER_LETTERS: Final = frozenset({"C", "E", "R", "U"})
# The pill tone of each state key; the text of the pill always says the state.
STATE_TONES: Final[dict[str, Tone]] = {
    "contracts.state_sure": Tone.SUCCESS,
    "contracts.state_check": Tone.WARNING,
    "contracts.state_confirmed": Tone.SUCCESS,
    "contracts.state_corrected": Tone.SUCCESS,
    "contracts.state_rejected": Tone.NEUTRAL,
}


def field_name(catalog: Catalog, field: FieldView) -> str:
    """The name of a field; a party field carries its number: "Party 1 - name"."""
    if field.party is None:
        return catalog.t(field.label_key)
    short = catalog.t(field.label_key.replace("contracts.field_", "contracts.short_", 1))
    return catalog.t("contracts.party_field", party=field.party, name=short)


def labelled(label: str, value: str) -> str:
    """A line of the form "Label: value"."""
    return f"{label}: {value}"


def joined(catalog: Catalog, first: str, second: str) -> str:
    """Two short parts on one line, with the catalog's separator between them."""
    return catalog.t("contracts.join_parts", first=first, second=second)


def one_line(text: str) -> str:
    """The text with every run of white space (a line break too) as one space."""
    return " ".join(text.split())


def wrapping_label(parent: QWidget) -> QLabel:
    """A label that wraps its text and lets the mouse select it."""
    label = QLabel(parent)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _chosen_style() -> str:
    tokens = active_tokens()
    return (
        f"#{FIELD_ROW_NAME} {{ background: {tokens.selection}; "
        f"border-left: {CHOSEN_BORDER_PX}px solid {tokens.primary}; }}"
    )


class FieldRow(QFrame):
    """One field of the contract: its name, pill, values, passage and reasons."""

    def __init__(
        self,
        field: FieldView,
        catalog: Catalog,
        *,
        chosen: bool,
        error: str | None,
        on_choose: Callable[[FieldKey], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._field = field
        self._on_choose = on_choose
        self.setObjectName(FIELD_ROW_NAME)
        name = field_name(catalog, field)
        self.setAccessibleName(name)
        self._build(catalog, name, error)
        self.set_chosen(chosen)

    @property
    def field(self) -> FieldView:
        """The field this row shows."""
        return self._field

    def set_chosen(self, chosen: bool) -> None:
        """Mark the row as the chosen one (a tinted band and a bar on the left)."""
        self.setStyleSheet(_chosen_style() if chosen else "")
        set_properties(self, {"chosen": "true" if chosen else None})

    def _build(self, catalog: Catalog, name: str, error: str | None) -> None:
        """Two lines of values and passage under the name, the reasons and a refusal if any."""
        field = self._field
        top = QHBoxLayout()
        name_label = QLabel(name, self)
        name_label.setWordWrap(True)
        pill = StatusPill(catalog.t(field.state_key), STATE_TONES[field.state_key], self)
        top.addWidget(name_label, 1)
        top.addWidget(pill, 0)
        column = QVBoxLayout(self)
        column.setContentsMargins(ROW_MARGIN_PX, ROW_MARGIN_PX, ROW_MARGIN_PX, ROW_MARGIN_PX)
        column.setSpacing(ROW_SPACING_PX)
        column.addLayout(top)
        column.addWidget(self._line(self._values_text(catalog)))
        page = catalog.t("contracts.field_page", page=field.page)
        passage = labelled(catalog.t("contracts.label_as_written"), one_line(field.as_written))
        column.addWidget(self._line(joined(catalog, page, passage)))
        if field.reason_keys:
            reasons = " ".join(catalog.t(key) for key in field.reason_keys)
            column.addWidget(self._line(labelled(catalog.t("contracts.label_reasons"), reasons)))
        if error is not None:
            column.addWidget(self._error_line(error))

    def _values_text(self, catalog: Catalog) -> str:
        """The value in use, and what DocSearch read when a person changed it."""
        field = self._field
        in_use = labelled(catalog.t("contracts.label_in_use"), field.value)
        if field.read_value is None:
            return in_use
        read = labelled(catalog.t("contracts.label_read"), field.read_value)
        return joined(catalog, in_use, read)

    def _line(self, text: str) -> QLabel:
        label = QLabel(text, self)
        label.setWordWrap(True)
        return label

    def _error_line(self, text: str) -> QLabel:
        label = self._line(text)
        set_properties(label, {"role": "error"})
        return label

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt name
        """A click on the row chooses its field."""
        self._on_choose(self._field.key)
        event.accept()


class FieldList(QWidget):
    """The column of field rows. It takes the keyboard: Up and Down move, C E R U answer."""

    move_requested = Signal(int)
    answer_requested = Signal(str)

    def __init__(
        self,
        catalog: Catalog,
        *,
        object_name: str,
        a11y_key: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        named(self, object_name)
        self._catalog = catalog
        self._a11y_key = a11y_key
        self.apply_texts()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._column.setSpacing(ROW_SPACING_PX)
        self._rows: list[FieldRow] = []

    def apply_texts(self) -> None:
        """The accessible name of the list, in the language now set."""
        self.setAccessibleName(self._catalog.t(self._a11y_key))

    def set_rows(self, rows: list[FieldRow]) -> None:
        """Replace the rows; the old ones are removed and deleted."""
        for old in self._rows:
            self._column.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
        self._rows = rows
        for row in rows:
            self._column.addWidget(row)

    def rows(self) -> list[FieldRow]:
        """The rows as they are shown now."""
        return list(self._rows)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Up and Down move the choice; C, E, R and U give the answers; other keys are not ours."""
        if event.key() == Qt.Key.Key_Up:
            self.move_requested.emit(-1)
            return
        if event.key() == Qt.Key.Key_Down:
            self.move_requested.emit(1)
            return
        letter = event.text().upper()
        if letter in ANSWER_LETTERS and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.answer_requested.emit(letter)
            return
        super().keyPressEvent(event)
