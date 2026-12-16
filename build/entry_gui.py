"""PyInstaller entry point of the desktop program ``DocSearch.exe`` (M6-T09).

``freeze_support`` must run first, as in ``entry_cli.py``: any worker process spawned from
the frozen program re-runs this executable with ``--multiprocessing-fork``.
"""

import multiprocessing
import sys

from docsearch.gui.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
