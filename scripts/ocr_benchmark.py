"""OCR benchmark entry point: CER, seconds per page and peak memory over the OCR grid (M3-T05).

Run from the repository root with the project venv:
    .venv\\Scripts\\python scripts/ocr_benchmark.py --help
The logic lives in ``docsearch_testkit.ocr_bench``; this file only starts it.
"""

from __future__ import annotations

import sys

from docsearch_testkit.ocr_bench.cli import main

if __name__ == "__main__":
    sys.exit(main())
