"""About facts shown in the app footer (M12-T13, D-092): version, author and source link.

Stdlib only. The URL is a constant; DocSearch never opens it itself. The user's click on the
link is handed to the operating system by the GUI.
"""

from __future__ import annotations

from typing import Final

from docsearch import __version__

AUTHOR: Final = "truongtphat"
REPO_URL: Final = "https://github.com/truongtphat/DocSearch"


def app_version() -> str:
    """The version of this build, as ``docsearch.__version__`` gives it."""
    return __version__
