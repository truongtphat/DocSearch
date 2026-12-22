"""Arrangement of the Invoices tab (M13-T11, M14-T13): the list card with its paging row, and the
keyboard order of the tab. Only widgets are placed here; no rule lives in this module.
"""

from __future__ import annotations

import itertools

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from docsearch.gui.widgets.card import Card


def paging_row(
    prev_button: QPushButton, page_label: QLabel, next_button: QPushButton, count_label: QLabel
) -> QHBoxLayout:
    """Previous, the page number and Next on the left; the row count on the right."""
    paging = QHBoxLayout()
    for widget in (prev_button, page_label, next_button):
        paging.addWidget(widget)
    paging.addStretch(1)
    paging.addWidget(count_label)
    return paging


def list_card(
    parent: QWidget,
    table: QWidget,
    status_label: QLabel,
    totals_label: QLabel,
    paging: QHBoxLayout,
) -> Card:
    """The list card: the table, the status line, the totals and the paging row, top to bottom."""
    card = Card("", parent)
    body = card.body()
    body.addWidget(table)
    body.addWidget(status_label)
    body.addWidget(totals_label)
    body.addLayout(paging)
    return card


def filter_card(parent: QWidget, filters: QWidget) -> Card:
    """The filter card: the filter row, its folded panel and the refused-filter line."""
    card = Card("", parent)
    card.body().addWidget(filters)
    return card


def chain_focus(widgets: list[QWidget]) -> None:
    """Keyboard order: each widget's Tab goes to the next one of ``widgets``."""
    for first, second in itertools.pairwise(widgets):
        QWidget.setTabOrder(first, second)
