"""Draws the answer bar of a record pane (M15-T36): the answers the view model allows for the
chosen field, and the bar's title. It holds no rule: the view model decides what may be answered."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contract_views import FieldView
from docsearch.gui.views.answer_bar import AnswerBar
from docsearch.gui.views.contract_field_rows import FieldRow, field_name
from docsearch.gui.views.record_pane_types import AnswerSource, AnswerView, PaneTexts


def draw_answers(
    bar: AnswerBar,
    field: FieldView | None,
    *,
    busy: bool,
    texts: PaneTexts,
    catalog: Catalog,
) -> None:
    """Set the answers allowed for ``field`` (none when no field is chosen) and the bar's title."""
    bar.set_busy(busy)
    bar.set_allowed(
        confirm=field is not None and field.can_confirm,
        correct=field is not None,
        reject=field is not None and field.can_reject,
        undo=field is not None and field.can_undo,
    )
    if field is None:
        bar.set_title(catalog.t(texts.bar_none))
    else:
        bar.set_title(catalog.t(texts.bar_chosen, field=field_name(catalog, field)))


def error_of[V: AnswerView](vm: AnswerSource[V], catalog: Catalog, key: FieldKey) -> str | None:
    """The refusal of the last answer, shown at the field it was about; None elsewhere."""
    if vm.answer_error is None or vm.answer_error_key != key:
        return None
    return catalog.t(vm.answer_error)


def build_rows[V: AnswerView](
    vm: AnswerSource[V],
    catalog: Catalog,
    fields: Sequence[FieldView],
    chosen: FieldKey | None,
    on_choose: Callable[[FieldKey], None],
) -> list[FieldRow]:
    """One row per field, in order; the chosen one is marked and a refusal shows at its field."""
    return [
        FieldRow(
            field,
            catalog,
            chosen=field.key == chosen,
            error=error_of(vm, catalog, field.key),
            on_choose=on_choose,
        )
        for field in fields
    ]


def scroll_down_to(scroll: QScrollArea, row: QWidget | None) -> None:
    """Scroll ``scroll`` so that ``row`` is visible; the horizontal position is kept as it was.
    Nothing happens for no row."""
    if row is None:
        return
    bar = scroll.horizontalScrollBar()
    left = bar.value()
    scroll.ensureWidgetVisible(row)
    bar.setValue(left)


def plain_scroll_area(parent: QWidget) -> QScrollArea:
    """A frameless scroll area whose content takes the width of the area and never scrolls
    sideways: the content is kept no wider than the area, so the fields keep their start."""
    scroll = QScrollArea(parent)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return scroll
