"""Write the M13-format config fixture used by ``test_m13_data_loads`` (M14-T23).

The file is written by the config writer of the M13 build (``write_settings``, unchanged since),
from synthetic settings: fictional folders, no personal data. Run once from the repository root:
``.venv\\Scripts\\python tests/compat/make_fixtures.py``. The index is not stored here: the test
builds it with the current code, and pins its schema version.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import OcrMode

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
CONFIG_FIXTURE = FIXTURES_DIR / "config_m13.toml"
FICTIONAL_ROOT = Path("D:/Synthetic/Contracts")


def m13_settings() -> Settings:
    """The settings a user of the M13 build might have saved (fictional values)."""
    return Settings(
        roots=(FICTIONAL_ROOT,),
        excluded_folders=("$RECYCLE.BIN", "System Volume Information", "Archive"),
        workers=2,
        ocr_mode=OcrMode.INDEX_ONLY,
        ocr_dpi=300,
        ui_language="en",
        notifications=True,
        nightly_enabled=True,
        nightly_time="02:30",
        auto_pause=True,
        auto_pause_cpu_percent=60,
        log_keep_days=90,
    )


def main() -> None:
    write_settings(m13_settings(), CONFIG_FIXTURE)


if __name__ == "__main__":
    main()
