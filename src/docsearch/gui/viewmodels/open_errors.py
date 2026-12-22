"""The catalog key of a failed "open in Explorer" (M14-T15), shared by folder rows and problems.

A missing file or folder says it moved; any other failure says the action could not be done. The
keys are the same texts the rest of the app uses. No Qt here.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.common.errors import DocSearchError
from docsearch.services.opening import FileMovedError

ERROR_ACTION = "error.action"
ERROR_MOVED = "error.moved"


def open_error_key(action: Callable[[], object]) -> str | None:
    """Run ``action`` (an open); the catalog key of its failure, or ``None`` when it succeeded."""
    try:
        action()
    except FileMovedError:
        return ERROR_MOVED
    except (DocSearchError, OSError):
        return ERROR_ACTION
    return None
