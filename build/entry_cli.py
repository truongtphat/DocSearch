"""PyInstaller entry point of the console program ``docsearch-cli.exe`` (M6-T09).

``freeze_support`` must run first: the OCR workers are started with the ``spawn`` method,
which in a frozen program re-runs this executable with ``--multiprocessing-fork``. Without
the call the command line rejects that option and every worker dies before reading a page.
"""

import multiprocessing

from docsearch.cli.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
