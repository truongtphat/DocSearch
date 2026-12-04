"""Size of the trigram table ``pages_tri`` on a synthetic 500-page index (M3-T10).

Two indexes hold the same synthetic pages: one stopped at schema version 3 (no trigram table) and
one at the current version. Their file sizes give the cost of fuzzy search in disk space. The
numbers are printed for the report; the test only checks that they are plausible. No real
document is read.
"""

from __future__ import annotations

from pathlib import Path

from tests.performance._synthetic_index import PAGES, fill_index

from docsearch.index.migrate import discover_migrations, open_migrated_index

MAX_RATIO = 3.0


def test_trigram_table_size_is_recorded_and_plausible(tmp_path: Path) -> None:
    without = tmp_path / "without_trigram.db"
    with_trigram = tmp_path / "with_trigram.db"
    fill_index(without, steps=3)
    fill_index(with_trigram, steps=len(discover_migrations()))
    size_without = without.stat().st_size
    size_with = with_trigram.stat().st_size
    ratio = size_with / size_without
    print(
        f"\ntrigram size: {PAGES} pages, without={size_without} B, "
        f"with={size_with} B, ratio={ratio:.3f}"
    )
    assert size_with > size_without
    assert ratio < MAX_RATIO
    conn = open_migrated_index(with_trigram)
    try:
        row = conn.execute("SELECT COUNT(*) FROM pages_tri WHERE pages_tri MATCH '\"hop\"'")
        found = row.fetchone()
        assert found is not None and int(str(found[0])) > 0
    finally:
        conn.close()
