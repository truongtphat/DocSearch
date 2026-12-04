"""Index maintenance (M5-T08): the rebuild estimate, the rebuild, the delete and their guards.

The status is a fake and the data folder is a temporary folder. No document is opened.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.services.indexing import open_default_index
from docsearch.services.maintenance import (
    MaintenanceError,
    MaintenanceService,
    RebuildEstimate,
    estimated_hours,
)
from docsearch.services.survey import DEFAULT_SEC_PER_PAGE


class FakeStatus:
    """Returns one fixed status report."""

    def __init__(self, report: StatusReport) -> None:
        self._report = report

    def snapshot(self) -> StatusReport:
        return self._report


def _indexed(total: int, pages_per_minute: float | None) -> StatusReport:
    return StatusReport(
        indexed=True,
        ocr=OcrProgress(total=total, pages_per_minute=pages_per_minute),
    )


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "app-data"
    folder.mkdir()
    monkeypatch.setenv(ENV_DATA_DIR, str(folder))
    return folder


def _service(status: StatusReport | None, data: Path) -> MaintenanceService:
    source = FakeStatus(status if status is not None else StatusReport(indexed=False))
    return MaintenanceService(source, data_dir=lambda: data, connect=open_default_index)


def _fill_index(data: Path) -> tuple[Path, Path, Path]:
    """Create index files, their side files and a copy, as the app would have left them."""
    index = data / "index.db"
    wal = data / "index.db-wal"
    copy = data / "copies" / "ab" / "abcdef.pdf"
    index.write_bytes(b"index")
    wal.write_bytes(b"wal")
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"copy")
    return index, wal, copy


def test_estimate_is_unknown_without_data(data_dir: Path) -> None:
    roots = (Path("D:/Contracts"),)
    assert _service(None, data_dir).estimate_rebuild(roots) == RebuildEstimate()
    assert not _service(None, data_dir).estimate_rebuild(roots).known


def test_estimate_is_unknown_without_roots(data_dir: Path) -> None:
    service = _service(_indexed(total=500, pages_per_minute=10.0), data_dir)
    assert service.estimate_rebuild(()).known is False


def test_estimate_uses_measured_rate(data_dir: Path) -> None:
    service = _service(_indexed(total=1200, pages_per_minute=2.0), data_dir)
    estimate = service.estimate_rebuild((Path("D:/Contracts"),))
    assert estimate.pages == 1200
    assert estimate.hours == 10.0


def test_estimate_falls_back_to_survey_speed_without_rate(data_dir: Path) -> None:
    service = _service(_indexed(total=1200, pages_per_minute=None), data_dir)
    estimate = service.estimate_rebuild((Path("D:/Contracts"),))
    assert estimate.hours == round(1200 * DEFAULT_SEC_PER_PAGE / 3600, 1)
    assert estimate.hours == 1.0


def test_estimated_hours_rounds_to_one_decimal() -> None:
    assert estimated_hours(100, 10.0) == 0.2
    assert estimated_hours(0, None) == 0.0


def test_rebuild_removes_index_and_copies_and_creates_empty_index(data_dir: Path) -> None:
    index, wal, copy = _fill_index(data_dir)
    _service(None, data_dir).rebuild_index((Path("D:/Contracts"),))
    assert not wal.exists()
    assert not copy.exists()
    assert not (data_dir / "copies").exists()
    assert index.is_file()
    assert index.read_bytes() != b"index"  # a fresh, migrated database replaced the old file


def test_delete_removes_index_and_copies(data_dir: Path) -> None:
    index, wal, copy = _fill_index(data_dir)
    _service(None, data_dir).delete_index((Path("D:/Contracts"),))
    assert not index.exists()
    assert not wal.exists()
    assert not copy.exists()


def test_delete_leaves_config_file_alone(data_dir: Path) -> None:
    config = data_dir / "config.toml"
    config.write_text("workers = 2\n", encoding="utf-8")
    _fill_index(data_dir)
    _service(None, data_dir).delete_index((Path("D:/Contracts"),))
    assert config.read_text(encoding="utf-8") == "workers = 2\n"


def test_path_outside_data_folder_is_refused(data_dir: Path, tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere" / "keep.db"
    outside.parent.mkdir()
    outside.write_bytes(b"keep")
    with pytest.raises(MaintenanceError):
        _service(None, data_dir).remove_inside_data(outside, ())
    assert outside.read_bytes() == b"keep"


def test_parent_traversal_out_of_data_folder_is_refused(data_dir: Path, tmp_path: Path) -> None:
    victim = tmp_path / "victim.db"
    victim.write_bytes(b"keep")
    crafted = data_dir / ".." / "victim.db"
    with pytest.raises(MaintenanceError):
        _service(None, data_dir).remove_inside_data(crafted, ())
    assert victim.read_bytes() == b"keep"


def test_data_folder_itself_is_refused(data_dir: Path) -> None:
    keep = data_dir / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    with pytest.raises(MaintenanceError):
        _service(None, data_dir).remove_inside_data(data_dir, ())
    assert keep.read_text(encoding="utf-8") == "keep"


def test_originals_under_a_configured_root_are_never_deleted(data_dir: Path) -> None:
    # A source folder that sits inside the data folder: its files must still be refused.
    source = data_dir / "originals"
    source.mkdir()
    document = source / "contract.pdf"
    document.write_bytes(b"original")
    with pytest.raises(MaintenanceError):
        _service(None, data_dir).remove_inside_data(document, (source,))
    assert document.read_bytes() == b"original"


def test_delete_index_refuses_when_a_root_holds_the_index(data_dir: Path) -> None:
    index, _wal, _copy = _fill_index(data_dir)
    with pytest.raises(MaintenanceError):
        _service(None, data_dir).delete_index((data_dir,))
    assert index.read_bytes() == b"index"
