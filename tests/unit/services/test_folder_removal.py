"""Folder removal decides by path and cleans every index table (M14-T24).

Each test runs on a real temporary index (see ``removal_support``).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.control import pending_removals
from docsearch.index.db import IndexConnection
from docsearch.services.copy_store import CopyStore
from tests.unit.services.removal_support import (
    add_failure,
    add_file,
    add_ocr_job,
    add_root,
    file_ids_in,
    fts_hits,
    fts_integrity_ok,
    make_service,
    open_index,
    rows_of_folder,
    snapshot,
    trigram_hits,
)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    yield connection
    connection.close()


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    return tmp_path / "docs"


def _count(conn: IndexConnection, sql: str, *params: object) -> int:
    row = conn.execute(sql, params).fetchone()
    return int(row[0])


def test_removed_folder_leaves_every_index_table(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    one = add_file(conn, root, docs / "A" / "one.pdf", text="zebra", content_hash="a" * 64)
    two = add_file(conn, root, docs / "A" / "sub" / "two.pdf", text="zebra zebra")
    x = add_file(conn, root, docs / "A" / "x.pdf", text="kiwi")
    add_failure(conn, docs / "A" / "bad.pdf")
    add_failure(conn, docs / "A" / "x.pdf", file_id=x)
    add_ocr_job(conn, two)
    service, spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A"], kept=[])

    assert report.files == 3
    assert report.folders == (docs / "A",)
    assert fts_hits(conn, "zebra") == 0
    assert trigram_hits(conn, "zebra") == 0
    assert _count(conn, "SELECT COUNT(*) FROM pages WHERE file_id IN (?, ?, ?)", one, two, x) == 0
    assert file_ids_in(conn, docs / "A") == []
    assert _count(conn, "SELECT COUNT(*) FROM failures") == 0
    assert _count(conn, "SELECT COUNT(*) FROM ocr_jobs") == 0
    assert _count(conn, "SELECT COUNT(*) FROM roots WHERE path = ?", str(docs / "A")) == 0
    assert fts_integrity_ok(conn)
    assert spy.paths == [
        docs / "A" / "one.pdf",
        docs / "A" / "sub" / "two.pdf",
        docs / "A" / "x.pdf",
    ]


def test_removed_text_is_kept_for_reuse_like_any_deleted_file(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_file(conn, root, docs / "A" / "one.pdf", text="zebra", content_hash="b" * 64)
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[])

    assert _count(conn, "SELECT COUNT(*) FROM removed_files WHERE hash = ?", "b" * 64) == 1


@pytest.mark.parametrize("other", ["AB", "A_1", "A%", "Ahoa", "a-b"])
def test_similar_named_folders_are_untouched(
    conn: IndexConnection, tmp_path: Path, docs: Path, other: str
) -> None:
    root_a = add_root(conn, docs / "A")
    add_file(conn, root_a, docs / "A" / "one.pdf", text="zebra")
    root_o = add_root(conn, docs / other)
    add_file(conn, root_o, docs / other / "keep.pdf", text="zebra")
    add_failure(conn, docs / other / "bad.pdf")
    before = snapshot(conn)
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[docs / other])

    after = snapshot(conn)
    for table, column in (("files", 2), ("failures", 0)):
        assert rows_of_folder(after[table], column, docs / other) == rows_of_folder(
            before[table], column, docs / other
        )
    assert rows_of_folder(after["roots"], 1, docs / other) == rows_of_folder(
        before["roots"], 1, docs / other
    )
    assert fts_hits(conn, "zebra") == 1
    assert file_ids_in(conn, docs / "A") == []


def test_vietnamese_case_difference_is_removed_as_the_same_folder(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "Hồ Sơ")
    add_file(conn, root, docs / "HỒ SƠ" / "tờ khai.pdf", text="mẫu")
    other_root = add_root(conn, docs / "Hồ Sơ Mới")
    add_file(conn, other_root, docs / "Hồ Sơ Mới" / "a.pdf", text="mẫu")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "Hồ Sơ"], kept=[])

    assert report.files == 1
    assert file_ids_in(conn, docs / "Hồ Sơ Mới") != []


def test_kept_folder_nested_in_removed_one_keeps_its_files_under_its_own_root(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root_a = add_root(conn, docs / "A")
    add_file(conn, root_a, docs / "A" / "one.pdf", text="zebra")
    kiwi = add_file(conn, root_a, docs / "A" / "keep" / "k.pdf", text="kiwi")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A"], kept=[docs / "A" / "keep"])

    assert report.files == 1
    assert fts_hits(conn, "kiwi") == 1
    assert fts_hits(conn, "zebra") == 0
    kept_root = _count(conn, "SELECT id FROM roots WHERE path = ?", str(docs / "A" / "keep"))
    assert _count(conn, "SELECT root_id FROM files WHERE id = ?", kiwi) == kept_root
    assert _count(conn, "SELECT COUNT(*) FROM roots WHERE path = ?", str(docs / "A")) == 0


def test_replaced_by_its_parent_drops_the_empty_child_root(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root_b = add_root(conn, docs / "A" / "B")
    lemon = add_file(conn, root_b, docs / "A" / "B" / "b.pdf", text="lemon")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A" / "B"], kept=[docs / "A"])

    assert report.files == 0
    assert fts_hits(conn, "lemon") == 1
    assert _count(conn, "SELECT COUNT(*) FROM files WHERE id = ?", lemon) == 1
    assert _count(conn, "SELECT COUNT(*) FROM roots WHERE path = ?", str(docs / "A" / "B")) == 0


def test_one_off_root_inside_goes_and_one_outside_stays(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    cli_root = add_root(conn, docs / "A" / "cli")
    add_file(conn, cli_root, docs / "A" / "cli" / "c.pdf", text="zebra")
    other_root = add_root(conn, docs / "other")
    outside = add_file(conn, other_root, docs / "other" / "o.pdf", text="zebra")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[])

    assert _count(conn, "SELECT COUNT(*) FROM roots WHERE path = ?", str(docs / "A" / "cli")) == 0
    assert _count(conn, "SELECT COUNT(*) FROM roots WHERE path = ?", str(docs / "other")) == 1
    assert _count(conn, "SELECT COUNT(*) FROM files WHERE id = ?", outside) == 1
    assert fts_hits(conn, "zebra") == 1


def test_path_only_failures_inside_go_and_kept_ones_stay(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_failure(conn, docs / "A" / "gone.pdf")
    add_failure(conn, docs / "A" / "keep" / "stay.pdf")
    add_file(conn, root, docs / "A" / "keep" / "k.pdf", text="kiwi")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[docs / "A" / "keep"])

    remaining = [str(row[0]) for row in conn.execute("SELECT path FROM failures").fetchall()]
    assert remaining == [str(docs / "A" / "keep" / "stay.pdf")]
    assert fts_hits(conn, "kiwi") == 1


def test_same_content_in_another_folder_keeps_its_copy(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    store_root = tmp_path / "app"
    shared, only_here = "c" * 64, "d" * 64
    root_a = add_root(conn, docs / "A")
    add_file(conn, root_a, docs / "A" / "one.pdf", text="zebra", content_hash=shared)
    add_file(conn, root_a, docs / "A" / "two.pdf", text="zebra", content_hash=only_here)
    root_b = add_root(conn, docs / "B")
    add_file(conn, root_b, docs / "B" / "same.pdf", text="zebra", content_hash=shared)
    store = CopyStore(lambda: store_root)
    for digest in (shared, only_here):
        copy = store.copy_path(digest)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(b"%PDF-1.4 synthetic")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[docs / "B"])

    assert store.copy_path(shared).is_file()
    assert not store.copy_path(only_here).exists()


def test_two_pending_folders_both_complete(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    add_file(conn, add_root(conn, docs / "A"), docs / "A" / "a.pdf", text="zebra")
    add_file(conn, add_root(conn, docs / "B"), docs / "B" / "b.pdf", text="zebra")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A", docs / "B"], kept=[])

    assert report.files == 2
    assert pending_removals(conn) == []
    assert fts_hits(conn, "zebra") == 0


def _add_invoice(conn: IndexConnection, file_id: int, number: str) -> None:
    """One e-invoice row with the columns the schema requires (synthetic values only)."""
    conn.execute(
        "INSERT INTO invoices (file_id, form, serial, number, issue_date, currency, seller_name, "
        "seller_key, buyer_name, buyer_key, total, total_minor, signature_present, kind) "
        "VALUES (?, 'F-01', 'AB/00', ?, '2026-01-02', 'VND', 'Seller Co', 'seller co', "
        "'Buyer Co', 'buyer co', '100', 10000, 1, 'invoice')",
        (file_id, number),
    )


def test_invoices_of_the_removed_folder_go_and_the_others_stay(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    gone = add_file(conn, root, docs / "A" / "inv.xml", text="hoa don")
    other_root = add_root(conn, docs / "B")
    kept = add_file(conn, other_root, docs / "B" / "inv.xml", text="hoa don")
    _add_invoice(conn, gone, "0000001")
    _add_invoice(conn, kept, "0000002")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    service.remove([docs / "A"], kept=[docs / "B"])

    numbers = [row[0] for row in conn.execute("SELECT number FROM invoices").fetchall()]
    assert numbers == ["0000002"]
    assert _count(conn, "SELECT COUNT(*) FROM invoice_lines") == 0


def test_a_finish_that_does_not_list_a_folder_leaves_it_alone(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_file(conn, root, docs / "A" / "one.pdf", text="zebra")
    before = snapshot(conn)
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.finish(kept=[docs / "B"])

    assert report.files == 0
    assert snapshot(conn) == before
