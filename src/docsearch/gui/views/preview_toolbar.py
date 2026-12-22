"""The toolbar above the page preview (M14-T11): the file and page, two groups, and the actions.

Row 1 is the file name (elided; the full path is the tooltip) and the page. Row 2 is the page group
(previous and next matching page), the match group (previous and next match on the page), a
spacer, then the primary button "Mở tại trang này", "Mở thư mục", "Sao chép chữ" and the ⋯ menu
(copy path, print, make a searchable copy). The actions run on the page shown: the hit last shown,
with its unit set to the unit of the view model. The toolbar holds no action logic: it calls the
view models. A copy notice becomes a toast on the preview card; errors stay in the message box.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Final

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.models import SearchHit
from docsearch.gui.actions import (
    NOTICE_COPIED_PATH,
    NOTICE_COPIED_TEXT,
    ActionsViewModel,
    ResultActions,
)
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import PREVIEW_BUTTON_NAMES
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.toast import Toast
from docsearch.gui.widgets.tooltips import tooltip_text
from docsearch.services.preview import PagePreview

COPY_NOTICES: Final = (NOTICE_COPIED_TEXT, NOTICE_COPIED_PATH)
PREV_GLYPH: Final = "\u2039"  # single left-pointing angle quotation mark
NEXT_GLYPH: Final = "\u203a"  # single right-pointing angle quotation mark
PREV_MATCH_KEYS: Final = "Shift+F3"
NEXT_MATCH_KEYS: Final = "F3"
HEIGHT_PADDING_PX: Final = 8


class _ElidedLabel(QLabel):
    """A label that shows its text elided to its width; :attr:`full_text` is the whole text."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    @property
    def full_text(self) -> str:
        """The text as it was set, before any eliding."""
        return self._full

    def set_full_text(self, text: str) -> None:
        """Set the text; it is elided to the width of the label."""
        self._full = text
        self._apply()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """No minimum width: the text is elided to whatever width the toolbar gets."""
        return QSize(0, super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        """Elide again to the new width."""
        super().resizeEvent(event)
        self._apply()

    def _apply(self) -> None:
        width = max(0, self.width())
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, width))


class PreviewToolbar(QFrame):
    """The header line and the button rows above the page preview; see the module docstring."""

    def __init__(
        self,
        view_model: PreviewViewModel,
        catalog: Catalog,
        actions: ActionsViewModel | None,
        *,
        toast_host: QWidget,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = view_model
        self._catalog = catalog
        self._actions = actions
        self._build()
        self._toast = Toast(toast_host)
        self._unsubscribers: list[Callable[[], None]] = [view_model.subscribe(self._redraw)]
        if actions is not None:
            self._unsubscribers.append(actions.subscribe(self._on_action))
        catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def dispose(self) -> None:
        """Stop listening to the view models; called when the preview is closed."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    @property
    def title_text(self) -> str:
        """The header line as it is set (the file name and the page), before eliding."""
        return self._title.full_text

    # --- building --------------------------------------------------------------------------
    def _build(self) -> None:
        self._title = _ElidedLabel(self)
        self._prev_page = ActionButton(PREV_GLYPH, Variant.GHOST, parent=self)
        self._next_page = ActionButton(NEXT_GLYPH, Variant.GHOST, parent=self)
        self._page_label = QLabel(self)
        self._prev_match = ActionButton(PREV_GLYPH, Variant.GHOST, parent=self)
        self._next_match = ActionButton(NEXT_GLYPH, Variant.GHOST, parent=self)
        self._match_label = QLabel(self)
        self._open_page = ActionButton(variant=Variant.PRIMARY, parent=self)
        self._open_folder = ActionButton(variant=Variant.SECONDARY, parent=self)
        self._copy_text = ActionButton(variant=Variant.SECONDARY, parent=self)
        self._more = ActionButton(variant=Variant.GHOST, parent=self)
        self._prev_page.clicked.connect(self._vm.previous_page)
        self._next_page.clicked.connect(self._vm.next_page)
        self._prev_match.clicked.connect(self._vm.previous_match)
        self._next_match.clicked.connect(self._vm.next_match)
        self._buttons: tuple[ActionButton, ...] = (
            self._prev_page,
            self._next_page,
            self._prev_match,
            self._next_match,
            self._open_page,
            self._open_folder,
            self._copy_text,
            self._more,
        )
        for button, name in zip(self._buttons, PREVIEW_BUTTON_NAMES, strict=True):
            button.setObjectName(name)
            button.setMinimumHeight(_min_height(button))
        for arrow in (self._prev_page, self._next_page, self._prev_match, self._next_match):
            arrow.setFixedWidth(TOKENS.button_height)
        if self._actions is not None:
            self._wire_actions(self._actions)
        else:
            for button in self._action_buttons():
                button.hide()
        self._build_layout()

    def _wire_actions(self, actions: ActionsViewModel) -> None:
        """The primary and secondary buttons call the actions; the ⋯ menu shows the other three."""
        self._ui = ResultActions(actions, self._catalog, self)
        self._open_page.clicked.connect(lambda _checked=False: self._run(actions.open_at_page))
        self._open_folder.clicked.connect(lambda _checked=False: self._run(actions.show_in_folder))
        self._copy_text.clicked.connect(lambda _checked=False: self._run(actions.copy_text))
        menu = QMenu(self._more)
        for entry in (self._ui.copy_path, self._ui.print_file, self._ui.searchable_copy):
            menu.addAction(entry)
        menu.aboutToShow.connect(lambda: self._ui.choose(self._page_hit()))
        self._more.setMenu(menu)

    def _action_buttons(self) -> tuple[ActionButton, ...]:
        return (self._open_page, self._open_folder, self._copy_text, self._more)

    def _build_layout(self) -> None:
        """Three rows: title, page and match groups, actions (narrow: M14-T11 fix rounds 2-3)."""
        _shrinkable(self._open_page)
        groups = QHBoxLayout()
        groups.setSpacing(TOKENS.padding // 2)
        for widget in (self._prev_page, self._page_label, self._next_page):
            groups.addWidget(widget)
        for widget in (self._prev_match, self._match_label, self._next_match):
            groups.addWidget(widget)
        actions = QHBoxLayout()
        for widget in self._action_buttons():
            actions.addWidget(widget)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._title)
        layout.addLayout(groups)
        layout.addLayout(actions)

    # --- texts -----------------------------------------------------------------------------
    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def _apply_texts(self) -> None:
        self._prev_page.setToolTip(self._t("preview.prev_page"))
        self._next_page.setToolTip(self._t("preview.next_page"))
        self._prev_match.setToolTip(tooltip_text(self._t("preview.prev"), PREV_MATCH_KEYS))
        self._next_match.setToolTip(tooltip_text(self._t("preview.next"), NEXT_MATCH_KEYS))
        for arrow, name in (
            (self._prev_page, self._t("preview.prev_page")),
            (self._next_page, self._t("preview.next_page")),
            (self._prev_match, self._t("preview.prev")),
            (self._next_match, self._t("preview.next")),
        ):
            arrow.setAccessibleName(name)
        self._open_page.setText(self._t("preview.open_page"))
        self._open_page.setToolTip(self._t("preview.open_page_tip"))
        self._open_folder.setText(self._t("preview.open_folder"))
        self._copy_text.setText(self._t("preview.copy_text"))
        self._more.setText(self._t("preview.more_mark"))
        self._more.setToolTip(self._t("preview.more"))
        self._redraw()

    # --- drawing ---------------------------------------------------------------------------
    def _redraw(self) -> None:
        shown = self._vm.current is not None
        ready = shown and not self._vm.busy
        for button in self._buttons:
            button.setEnabled(ready)
        self._title.set_full_text(self._title_text())
        self._title.setToolTip(self._full_path())
        self._page_label.setText(self._page_text())
        self._match_label.setText(self._match_text())

    def _full_path(self) -> str:
        file = self._vm.file
        return "" if file is None else str(file)

    def _title_text(self) -> str:
        file = self._vm.file
        if file is None:
            return ""
        page = self._short_page_text()
        return self._t("preview.header", name=file.name, page=page) if page else file.name

    def _short_page_text(self) -> str:
        current = self._vm.current
        if current is not None and current.layout_page is not None:
            return self._layout_text(current)
        unit = self._vm.unit
        return "" if unit is None else self._t("preview.page_only", unit=unit)

    def _page_text(self) -> str:
        current = self._vm.current
        if current is None:
            return ""
        if current.layout_page is not None:
            return self._layout_text(current)
        unit = self._vm.unit
        if unit is None:
            return ""
        return self._t("preview.page_group", unit=unit, units=current.unit_count)

    def _layout_text(self, current: PagePreview) -> str:
        page = current.layout_page or 0
        return self._t("preview.layout_page", page=page, pages=current.layout_page_count or page)

    def _match_text(self) -> str:
        if self._vm.current is None:
            return ""
        match, matches = self._vm.highlight
        if matches == 0:
            return self._t("preview.match_none")
        return self._t("preview.match_group", match=match, matches=matches)

    # --- actions ---------------------------------------------------------------------------
    def _page_hit(self) -> SearchHit | None:
        """The hit last shown, moved to the page the preview shows (M14-T11)."""
        hit = self._vm.hit
        unit = self._vm.unit
        if hit is None or unit is None:
            return None
        return replace(hit, unit_number=unit)

    def _run(self, action: Callable[[SearchHit], None]) -> None:
        hit = self._page_hit()
        if hit is not None:
            action(hit)

    def _on_action(self) -> None:
        """A copy that worked confirms with a toast; errors are shown by the result views."""
        if self._actions is None or self._actions.error is not None:
            return
        notice = self._actions.notice
        if notice is not None and notice.key in COPY_NOTICES:
            self._toast.show_message(self._t(notice.key))


def _min_height(widget: QWidget) -> int:
    """A control is never shorter than the font needs (the diacritic rule, M14-T02)."""
    return max(TOKENS.button_small_height, widget.fontMetrics().height() + HEIGHT_PADDING_PX)


def _shrinkable(widget: QWidget) -> None:
    """Let ``widget`` shrink below its text width (its horizontal size policy is Ignored)."""
    policy = widget.sizePolicy()
    policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
    widget.setSizePolicy(policy)
