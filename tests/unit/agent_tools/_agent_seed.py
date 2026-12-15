"""Seed a synthetic index for the agent tool tests (M12-T02). All names and text are invented.

Shared by the tool tests so that every test sees the same small corpus: two indexed folders,
four files and one file with an OCR page. ``marker`` (when given) is put into one page, so the
no-text test can look for it in results.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from docsearch.domain.enums import FileKind, TextSource
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

HOSO: Final = Path("D:\\Hoso")
KHAC: Final = Path("D:\\Khac")
ROOTS: Final[tuple[Path, ...]] = (HOSO, KHAC)
PACKS = languages.builtin_registry().enabled(("vi", "en"))

F_HD: Final = Path("D:\\Hoso\\2024\\Hop dong\\HD_mau.pdf")
F_DOCX: Final = Path("D:\\Hoso\\2023\\Phap ly\\Mau_hop_dong.docx")
F_SCAN: Final = Path("D:\\Hoso\\2022\\scan_hop_dong.pdf")
F_OTHER: Final = Path("D:\\Khac\\hop_dong_khac.pdf")


def seed_index(folder: Path, *, marker: str = "") -> dict[str, int]:
    """Write the synthetic index to ``folder/index.db``; return the file ids by short key."""
    conn = open_index(folder)
    body = "Ben A dong y cho Ben B thue can nha theo hop dong mau."
    if marker:
        body = f"{body} {marker}"
    ids = {
        "hd": add_file(
            conn,
            F_HD,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 2, 1),
            pages=[make_page(1, "Hop dong thue nha mau"), make_page(2, body)],
            root=HOSO,
        ),
        "docx": add_file(
            conn,
            F_DOCX,
            kind=FileKind.DOCX,
            mtime_ns=local_ns(2023, 7, 1),
            pages=[make_page(1, "Mau hop dong thue nha")],
            root=HOSO,
        ),
        "scan": add_file(
            conn,
            F_SCAN,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2022, 3, 3),
            pages=[make_page(1, "Ban quet scan thue nha", source=TextSource.OCR, confidence=0.91)],
            root=HOSO,
        ),
        "other": add_file(
            conn,
            F_OTHER,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2020, 6, 15),
            pages=[make_page(1, "hop dong khac")],
            root=KHAC,
        ),
    }
    conn.close()
    return ids


def connect_to(db: Path) -> Callable[[], IndexConnection]:
    """A connect function that opens the migrated index ``db`` afresh on every call."""

    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return connect
