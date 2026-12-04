"""Shared helpers for the search, index and open command tests (M2-T11).

The fake opener records what would have been started, so no viewer ever opens in tests. The
seeding helper writes synthetic pages into the app data folder the CLI reads from.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common.paths import app_data_dir
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import PageRecord
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

OPENER_FACTORY = "docsearch.services.container.default_opener"
BODY_TEXT = "Bên A đồng ý cho Bên B thuê căn nhà theo hợp đồng thuê nhà số 15/2024."


class FakeOpener:
    """Stands in for :class:`docsearch.platform.opener.WindowsOpener`."""

    def __init__(self) -> None:
        self.opened: list[tuple[Path, int]] = []
        self.shown: list[Path] = []

    def open_at_page(self, path: Path, page: int) -> str:
        self.opened.append((path, page))
        return "fake"

    def show_in_folder(self, path: Path) -> None:
        self.shown.append(path)


def install_fake_opener(monkeypatch: pytest.MonkeyPatch) -> FakeOpener:
    """Make the container build a :class:`FakeOpener` for this test."""
    fake = FakeOpener()
    monkeypatch.setattr(OPENER_FACTORY, lambda: fake)
    return fake


def seed_default_index(pages: list[PageRecord] | None = None) -> Path:
    """Write a small synthetic index into the app data folder and return its folder.

    The default set: a text PDF with the phrase on page 2, a scanned PDF read by OCR at 91%, and
    a Word file. Pass ``pages`` to seed one extra PDF with those pages.
    """
    folder = app_data_dir()
    conn = open_index(folder)
    try:
        add_file(
            conn,
            Path("D:\\Tai lieu\\2024\\Hop dong\\HD_thue_nha_Q7.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 2, 1),
            pages=[make_page(1, "Trang dau"), make_page(2, BODY_TEXT)],
        )
        add_file(
            conn,
            Path("D:\\Tai lieu\\2022\\scan_hop_dong.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2022, 3, 3),
            pages=[make_page(1, "Hop dong thue nha scan", source=TextSource.OCR, confidence=0.91)],
        )
        add_file(
            conn,
            Path("D:\\Tai lieu\\2023\\Mau_hop_dong.docx"),
            kind=FileKind.DOCX,
            mtime_ns=local_ns(2023, 7, 1),
            pages=[make_page(1, "MẪU HỢP ĐỒNG THUÊ NHÀ Ở")],
        )
        if pages is not None:
            add_file(
                conn,
                Path("D:\\Tai lieu\\2021\\nhieu_trang.pdf"),
                kind=FileKind.PDF,
                mtime_ns=local_ns(2021, 5, 5),
                pages=pages,
            )
    finally:
        conn.close()
    return folder
