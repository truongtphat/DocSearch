"""The parts a record pane is built from (M15-T36): the view protocols it reads, the texts
and object names it takes from outside, and the header base :class:`RecordHeader` (a widget).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

from PySide6.QtWidgets import QPushButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contract_views import FieldView
from docsearch.gui.views.answer_bar import BarNames, BarTexts


class AnswerView(Protocol):
    """What the pane reads of a record: its id and its fields."""

    @property
    def id(self) -> int:
        """The id of the record."""
        ...

    @property
    def fields(self) -> Sequence[FieldView]:
        """Every field of the record, in the order they are shown."""
        ...


V_co = TypeVar("V_co", bound=AnswerView, covariant=True)


class AnswerSource(Protocol[V_co]):
    """The view model of a pane: the selected record and the four answers with their refusal."""

    @property
    def selected(self) -> V_co | None:
        """The record in full, or None when none is selected (or the selection is not a record)."""
        ...

    @property
    def answering(self) -> bool:
        """True while an answer runs."""
        ...

    @property
    def answer_error(self) -> str | None:
        """The catalog key of the refusal of the last answer, or None."""
        ...

    @property
    def answer_error_key(self) -> FieldKey | None:
        """The field the refusal is about, or None."""
        ...

    def confirm(self, key: FieldKey) -> None:
        """Confirm the field."""
        ...

    def correct(self, key: FieldKey, text: str) -> None:
        """Save a corrected value for the field."""
        ...

    def reject(self, key: FieldKey) -> None:
        """Reject the field."""
        ...

    def undo(self, key: FieldKey) -> None:
        """Undo the last answer to the field."""
        ...


class RecordHeader[V: AnswerView](QWidget):
    """The header above the fields: the two file buttons and the record drawn from its view.

    A screen's header inherits this class; it sets ``open_file_button`` and ``folder_button``,
    and draws the view in :meth:`show_view`, keeping it for a language change.
    """

    open_file_button: QPushButton
    folder_button: QPushButton

    def apply_texts(self) -> None:
        """Set the texts of the header; a record shown is drawn again."""
        raise NotImplementedError

    def show_view(self, view: V) -> None:
        """Show ``view`` in the header and keep it for a language change."""
        raise NotImplementedError


type HeaderFactory[V: AnswerView] = Callable[[Catalog, QWidget], RecordHeader[V]]


@dataclass(frozen=True, slots=True)
class PaneTexts:
    """The catalog keys of the pane's own words; the answer bar's words are in ``bar``."""

    a11y_detail: str
    a11y_fields: str
    label_fields: str
    detail_hint: str
    keys_hint: str
    bar_none: str
    bar_chosen: str
    bar: BarTexts


@dataclass(frozen=True, slots=True)
class PaneNames:
    """The object names of the pane's field list and of its answer bar."""

    fields: str
    bar: BarNames


def field_of(fields: Sequence[FieldView], key: FieldKey | None) -> FieldView | None:
    if key is None:
        return None
    return next((field for field in fields if field.key == key), None)
