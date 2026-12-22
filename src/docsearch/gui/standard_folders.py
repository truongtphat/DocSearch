"""The folders the first-run wizard offers: the user's Documents and Desktop (M14-T18).

The paths come from ``QStandardPaths`` here, in the composition code; the wizard only receives
``SuggestedFolder`` values, so tests pass their own. Nothing is read from a folder until its box is
ticked. A location the system does not know is left out.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QStandardPaths

from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder

DOCUMENTS_NAME_KEY = "wizard.folder_documents"
DESKTOP_NAME_KEY = "wizard.folder_desktop"


def standard_folders() -> tuple[SuggestedFolder, ...]:
    """Documents, then Desktop, of the signed-in user; an unknown location is left out."""
    locations = (
        (DOCUMENTS_NAME_KEY, QStandardPaths.StandardLocation.DocumentsLocation),
        (DESKTOP_NAME_KEY, QStandardPaths.StandardLocation.DesktopLocation),
    )
    found: list[SuggestedFolder] = []
    for name_key, location in locations:
        text = QStandardPaths.writableLocation(location)
        if text:
            found.append(SuggestedFolder(name_key, Path(text)))
    return tuple(found)
