"""The Help (?) button: the user guide in a window inside the app (M8-T15, D-070).

The guide is ``user-guide.vi.md`` for Vietnamese and ``user-guide.md`` for every other UI
language. The text is read through the actions view model, so a missing guide shows the same
"moved or deleted" message as a missing result. One Help window is kept per owner and reused.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from docsearch.common.paths import docs_dir
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.views.help_window import HelpWindow

GUIDE_FILE_VI: Final = "user-guide.vi.md"
GUIDE_FILE_EN: Final = "user-guide.md"
VIETNAMESE: Final = "vi"
TITLE_KEY: Final = "help.title"


def user_guide_path(language: str) -> Path:
    """The guide for a UI language: the Vietnamese one for ``vi``, the English one otherwise."""
    name = GUIDE_FILE_VI if language == VIETNAMESE else GUIDE_FILE_EN
    return docs_dir() / name


class UserGuide:
    """Shows the guide of the catalog's current language. Collaborators are injected."""

    def __init__(
        self,
        *,
        catalog: Catalog,
        actions: ActionsViewModel,
        locate: Callable[[str], Path] = user_guide_path,
    ) -> None:
        self._catalog = catalog
        self._actions = actions
        self._locate = locate
        self._window: HelpWindow | None = None

    @property
    def shown_window(self) -> HelpWindow | None:
        """The Help window once it has been opened; ``None`` before that."""
        return self._window

    def open(self) -> None:
        """Show the guide in the Help window; a missing guide sets the error and shows nothing."""
        path = self._locate(self._catalog.language)
        text = self._actions.load_guide(path)
        if text is None:
            return
        if self._window is None:
            self._window = HelpWindow()
        self._window.show_guide(self._catalog.t(TITLE_KEY), text, path.parent)
