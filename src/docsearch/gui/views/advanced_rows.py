"""Small helpers of the Advanced panel (M11-T14): the option orders of the combo boxes, the
date-box and disabled-item drawing. No rule lives here: the view model decides what is allowed
and the panel only draws it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date

from PySide6.QtCore import QDate, QObject
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QComboBox, QDateEdit, QHBoxLayout, QLabel, QWidget

from docsearch.domain.search_spec import Period, SortOrder
from docsearch.search.query import MatchType

# The combo boxes store the position in these tuples; the texts come from the catalog.
MATCH_ORDER: tuple[MatchType, ...] = tuple(MatchType)
SORT_ORDER: tuple[SortOrder, ...] = tuple(SortOrder)
PERIOD_ORDER: tuple[Period, ...] = tuple(Period)
# Width of the combo boxes in characters (see combo_box); longer texts are clipped in the box.
MATCH_CHARS = 12
SORT_CHARS = 16
PERIOD_CHARS = 12
# Space between the "Group by file" box and the dates on the same line.
GROUP_GAP_PX = 18
# Width of a date box in pixels: the lines fit a 1280 px window.
DATE_BOX_MIN_PX = 120
# Earliest date the date boxes accept; it stands for "any date" (no limit).
DATE_MIN = QDate(1900, 1, 1)


def period_key(period: Period) -> str:
    """The catalog key of a quick period, for example ``advanced.period_last_7_days``."""
    return f"advanced.period_{period.value.replace('-', '_')}"


def muted_label(parent: QWidget) -> QLabel:
    """A label of the panel; the stylesheet draws it in the muted colour (M8-T05)."""
    label = QLabel(parent)
    label.setProperty("role", "muted")
    return label


def date_box(parent: QWidget) -> QDateEdit:
    """A date box that shows ``DATE_MIN`` as "any date" (the special text is set by the panel)."""
    box = QDateEdit(parent)
    box.setCalendarPopup(True)
    box.setDisplayFormat("yyyy-MM-dd")
    box.setMinimumDate(DATE_MIN)
    box.setDate(DATE_MIN)
    box.setMinimumWidth(DATE_BOX_MIN_PX)
    return box


def qdate_to_day(value: QDate) -> date:
    """The calendar day of a Qt date."""
    return date(value.year(), value.month(), value.day())


def day_of(box: QDateEdit) -> date | None:
    """The day a date box shows, or ``None`` when it shows "any date"."""
    value = box.date()
    return None if value == box.minimumDate() else qdate_to_day(value)


def show_day(box: QDateEdit, value: date | None) -> None:
    """Show ``value`` in a date box; the minimum date stands for "any" (no limit)."""
    box.setDate(DATE_MIN if value is None else QDate(value.year, value.month, value.day))


@contextmanager
def signals_blocked(*widgets: QObject) -> Iterator[None]:
    """Block the signals of ``widgets`` inside the block; each one gets its old state back."""
    previous = [widget.blockSignals(True) for widget in widgets]
    try:
        yield
    finally:
        for widget, was_blocked in zip(widgets, previous, strict=True):
            widget.blockSignals(was_blocked)


def apply_match_items(
    model: QStandardItemModel,
    disabled: Mapping[MatchType, str],
    translate: Callable[..., str],
) -> None:
    """Enable every match item except those in ``disabled``; each disabled one gets its tooltip.

    ``disabled`` maps a match type to the catalog key of its tooltip; ``translate`` is the
    catalog's ``t``.
    """
    for index, match in enumerate(MATCH_ORDER):
        item = model.item(index)
        tip_key = disabled.get(match)
        item.setEnabled(tip_key is None)
        item.setToolTip("" if tip_key is None else translate(tip_key))


def combo_box(
    parent: QWidget, count: int, chars: int, model: QStandardItemModel | None = None
) -> QComboBox:
    """A combo box with ``count`` empty items; the texts are set by the panel. The box is
    ``chars`` characters wide, not as wide as its longest text, so the rows fit 1280 px. ``model``
    is set before the items are added, so they live in it (the match box disables items)."""
    box = QComboBox(parent)
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(chars)
    if model is not None:
        box.setModel(model)
    for _index in range(count):
        box.addItem("")
    return box


def add_all(row: QHBoxLayout, widgets: Sequence[QWidget]) -> None:
    """Add the widgets to a row, in order."""
    for widget in widgets:
        row.addWidget(widget)
