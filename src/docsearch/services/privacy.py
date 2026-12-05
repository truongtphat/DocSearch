"""Privacy of the app data folder at start-up (M6-T08).

The data folder holds the index, the searchable copies and the logs, so it is restricted to the
current Windows user. A failure is logged with its reason and the app keeps running: the
folder is then not private, and the log says so. The restriction itself is idempotent.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from docsearch.platform.acl import AclError, restrict_to_current_user

log = logging.getLogger("docsearch.privacy")

Restrict = Callable[[Path], bool]


def secure_data_dir(path: Path, restrict: Restrict = restrict_to_current_user) -> bool:
    """Restrict the data folder at ``path``. Returns ``False`` (and logs a warning) on failure."""
    try:
        return restrict(path)
    except AclError as exc:
        log.warning("data folder not restricted to the current user: %s", exc.message)
        return False
