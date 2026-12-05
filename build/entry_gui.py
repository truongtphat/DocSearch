"""PyInstaller entry point of the desktop program ``DocSearch.exe`` (M6-T09)."""

import sys

from docsearch.gui.app import main

if __name__ == "__main__":
    sys.exit(main())
