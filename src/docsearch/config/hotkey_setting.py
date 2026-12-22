"""The saved global shortcut (M14-T12): read from the config file with a fallback to the default.

Kept apart from ``loader.py`` to stay under the module size limit. The shortcut text is checked
and normalised by ``common/hotkey_text``; nothing here touches Win32.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from docsearch.common.hotkey_text import normalised_hotkey

_LOG = logging.getLogger("docsearch.config")


def read_hotkey(raw: Mapping[str, Any], default: str) -> str:
    """The saved shortcut, normalised (``win+q`` gives ``Win+Q``). Empty means none. Text that is
    not a usable shortcut is logged by its key only and replaced by the default, so a bad file
    never stops the app."""
    value = raw.get("hotkey", default)
    if isinstance(value, str) and not value:
        return ""
    normalised = normalised_hotkey(value) if isinstance(value, str) else ""
    if normalised:
        return normalised
    _LOG.warning("hotkey ignored, not a usable shortcut: default used")
    return default
