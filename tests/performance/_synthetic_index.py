"""Synthetic 500-page index shared by the trigram size and fuzzy speed tests (M3-T10).

All text is invented, drawn from a small vocabulary with Vietnamese accents.
"""

from __future__ import annotations

import random
from pathlib import Path

from tests.unit.search._index_seed import add_file, local_ns, make_page

from docsearch.domain.enums import FileKind
from docsearch.index.db import connect
from docsearch.index.migrate import apply_migrations, discover_migrations

PAGES = 500
PAGES_PER_FILE = 20
WORDS_PER_PAGE = 180
SEED = 7
VOCABULARY = (
    "Hợp",
    "đồng",
    "thuê",
    "nhà",
    "quận",
    "báo",
    "cáo",
    "tài",
    "chính",
    "kỳ",
    "số",
    "ngày",
    "tháng",
    "năm",
    "bán",
    "mua",
    "đơn",
    "vị",
    "tiền",
    "tệ",
    "khoản",
    "phí",
    "lương",
    "thương",
    "mại",
    "dịch",
    "vụ",
    "công",
    "ty",
    "cổ",
    "phần",
    "trách",
    "nhiệm",
    "hữu",
    "hạn",
    "địa",
    "chỉ",
)


def page_texts() -> list[str]:
    """The text of every synthetic page, the same on every run."""
    rng = random.Random(SEED)
    return [" ".join(rng.choice(VOCABULARY) for _ in range(WORDS_PER_PAGE)) for _ in range(PAGES)]


def fill_index(db_path: Path, steps: int) -> None:
    """Write the synthetic pages into ``db_path`` after migrating it to ``steps`` migrations."""
    migrations = discover_migrations()
    conn = connect(db_path)
    try:
        apply_migrations(conn, migrations[:steps])
        texts = page_texts()
        for index in range(0, PAGES, PAGES_PER_FILE):
            chunk = texts[index : index + PAGES_PER_FILE]
            add_file(
                conn,
                Path(f"D:/Tai lieu/size/doc_{index:04d}.pdf"),
                kind=FileKind.PDF,
                mtime_ns=local_ns(2024, 1, 1),
                pages=[make_page(number, text) for number, text in enumerate(chunk, start=1)],
            )
    finally:
        conn.close()
