"""The field step of the indexer daemon (M15-T07): its place in the order and its failures."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import DaemonActivity, RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.control import ACTIVITY_KEY, read_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.daemon import ERROR_KEY, DaemonConfig, IndexerDaemon, request_stop
from docsearch.services.field_pass import FieldPassCounts

ROOT = Path("Synthetic")


class FieldsFailedError(DocSearchError):
    """Stands in for a field step that fails with a known error."""


class Recorder:
    """One log shared by the fakes, so the order of the steps is visible."""

    def __init__(self) -> None:
        self.log: list[str] = []


class FakeScan:
    def __init__(self, recorder: Recorder) -> None:
        self._recorder = recorder

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        self._recorder.log.append("scan-watch" if kind is RunKind.WATCH else "scan")
        return RunSummary(kind=kind, started=datetime.now(UTC))


class FakeOcr:
    def __init__(self, recorder: Recorder) -> None:
        self._recorder = recorder

    def run(self) -> object:
        self._recorder.log.append("ocr")
        return None


class FakeFields:
    """A field step; ``enabled`` False mimics an empty registry, ``error`` makes it raise."""

    def __init__(
        self, recorder: Recorder, *, enabled: bool = True, error: DocSearchError | None = None
    ) -> None:
        self._recorder = recorder
        self._enabled = enabled
        self._error = error
        self.runs = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    def run(self) -> FieldPassCounts:
        self.runs += 1
        self._recorder.log.append("fields")
        if self._error is not None:
            raise self._error
        return FieldPassCounts()


class FakeWatch:
    """Reports one burst of changes under the root, once."""

    def __init__(self) -> None:
        self._due: frozenset[Path] = frozenset({ROOT})

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def take_due(self) -> frozenset[Path]:
        due, self._due = self._due, frozenset()
        return due


def _connect(db: Path) -> IndexConnection:
    return open_migrated_index(db)


def _daemon(db: Path, recorder: Recorder, fields: FakeFields | None) -> IndexerDaemon:
    return IndexerDaemon(
        indexing=FakeScan(recorder),
        ocr_pass=lambda: FakeOcr(recorder),
        connect=lambda: _connect(db),
        roots=(ROOT,),
        sleep=lambda seconds: None,
        config=DaemonConfig(idle_seconds=1.0),
        fields=fields,
    )


def _control(db: Path, key: str) -> str | None:
    conn = _connect(db)
    try:
        return read_control(conn, key)
    finally:
        conn.close()


def test_one_pass_runs_scan_then_ocr_then_fields(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    recorder = Recorder()

    _daemon(db, recorder, FakeFields(recorder)).run_once()

    assert recorder.log == ["scan", "ocr", "fields"]
    assert _control(db, ACTIVITY_KEY) == DaemonActivity.FIELDS


def test_a_watch_pass_is_followed_by_the_field_step(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    recorder = Recorder()

    def stop_on_first_sleep(seconds: float) -> None:
        conn = _connect(db)
        try:
            request_stop(conn)
        finally:
            conn.close()

    daemon = IndexerDaemon(
        indexing=FakeScan(recorder),
        ocr_pass=lambda: FakeOcr(recorder),
        connect=lambda: _connect(db),
        roots=(ROOT,),
        sleep=stop_on_first_sleep,
        config=DaemonConfig(idle_seconds=1.0),
        first_kind=None,
        watcher=FakeWatch(),
        fields=FakeFields(recorder),
    )

    daemon.run()

    assert recorder.log == ["scan-watch", "fields"]


def test_an_error_in_the_field_step_is_recorded_and_the_other_steps_ran(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    recorder = Recorder()

    _daemon(db, recorder, FakeFields(recorder, error=FieldsFailedError("synthetic"))).run_once()

    assert recorder.log == ["scan", "ocr", "fields"]
    assert _control(db, ERROR_KEY) == "FieldsFailedError"


def test_no_reader_means_no_field_step_and_no_activity(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    recorder = Recorder()
    fields = FakeFields(recorder, enabled=False)

    _daemon(db, recorder, fields).run_once()

    assert recorder.log == ["scan", "ocr"]
    assert fields.runs == 0
    assert _control(db, ACTIVITY_KEY) == DaemonActivity.READING  # never "fields"


def test_a_daemon_without_a_field_step_runs_two_passes(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    recorder = Recorder()

    _daemon(db, recorder, None).run_once()

    assert recorder.log == ["scan", "ocr"]


def test_the_field_activity_value_is_fixed() -> None:
    assert DaemonActivity.FIELDS.value == "fields"
