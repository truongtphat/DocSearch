"""The Extract archives view model (M9-T10), without Qt.

A deferred runner holds the work until the test runs it, so the tests can look at the stage
while planning or extracting, and cancel in between. Paths and names are synthetic.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from docsearch.common.errors import ArchiveCorruptError
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
    PlanAction,
    PlannedArchive,
)
from docsearch.domain.enums import ArchiveKind, FailureReason
from docsearch.gui.viewmodels.archives_vm import ArchivesStage, ArchivesViewModel

ROOT = Path("synthetic-root")


class DeferredRunner:
    """Keeps each (work, done) pair until :meth:`run_pending` runs it, like a worker thread."""

    def __init__(self) -> None:
        self.pending: list[tuple[Callable[[], object], Callable[[object], None]]] = []

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        self.pending.append((work, done))

    def run_pending(self) -> None:
        """Run every queued job in order, delivering each result."""
        while self.pending:
            work, done = self.pending.pop(0)
            done(work())


@dataclass
class FakePlanner:
    plan_result: ArchivePlan | None = None
    summary_result: ArchiveRunSummary | None = None
    plan_error: Exception | None = None
    extract_error: Exception | None = None
    progress_events: tuple[ArchiveProgress, ...] = ()
    plan_roots: list[Sequence[Path] | None] = field(default_factory=list)
    extract_calls: list[ArchivePlan] = field(default_factory=list)
    cancel_answers: list[bool] = field(default_factory=list)

    def plan(self, roots: Sequence[Path] | None = None) -> ArchivePlan:
        self.plan_roots.append(roots)
        if self.plan_error is not None:
            raise self.plan_error
        assert self.plan_result is not None
        return self.plan_result

    def extract(
        self,
        plan: ArchivePlan,
        *,
        progress: Callable[[ArchiveProgress], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> ArchiveRunSummary:
        self.extract_calls.append(plan)
        if self.extract_error is not None:
            raise self.extract_error
        for event in self.progress_events:
            if progress is not None:
                progress(event)
        if cancel is not None:
            self.cancel_answers.append(cancel())
        assert self.summary_result is not None
        return self.summary_result


def _item(name: str, action: PlanAction) -> PlannedArchive:
    return PlannedArchive(
        path=ROOT / name,
        kind=ArchiveKind.ZIP,
        size=2 * 1024 * 1024,
        mtime_ns=0,
        target=ROOT / f"{Path(name).stem}_extracted",
        action=action,
    )


def _plan(extract: int) -> ArchivePlan:
    items = [_item(f"archive_{n}.zip", PlanAction.EXTRACT) for n in range(extract)]
    items.append(_item("already.zip", PlanAction.SKIP_DONE))
    return ArchivePlan(items=tuple(items), unreadable=0)


def _summary(
    *,
    failed: dict[FailureReason, int] | None = None,
    cancelled: bool = False,
) -> ArchiveRunSummary:
    return ArchiveRunSummary(
        extracted=2,
        skipped_done=1,
        skipped_target_exists=1,
        changed=1,
        failed=failed or {},
        files_written=7,
        bytes_written=3 * 1024 * 1024,
        nested=0,
        too_deep=0,
        cancelled=cancelled,
    )


def _vm(
    planner: FakePlanner, runner: DeferredRunner | None = None
) -> tuple[ArchivesViewModel, DeferredRunner, list[int]]:
    """A view model, its runner, and a list that counts the calls of ``update_now``."""
    deferred = DeferredRunner() if runner is None else runner
    updates: list[int] = []
    vm = ArchivesViewModel(
        service=planner,
        runner=deferred,
        roots=lambda: (ROOT,),
        update_now=lambda: updates.append(1),
    )
    return vm, deferred, updates


def _planned(planner: FakePlanner, extract: int = 2) -> tuple[ArchivesViewModel, DeferredRunner]:
    """A view model whose plan has been delivered, with the runner it uses."""
    planner.plan_result = _plan(extract)
    vm, runner, _ = _vm(planner)
    vm.start_plan()
    runner.run_pending()
    return vm, runner


def test_planning_shows_planning_until_the_work_is_delivered() -> None:
    planner = FakePlanner(plan_result=_plan(2))
    vm, runner, _ = _vm(planner)

    vm.start_plan()

    assert vm.stage is ArchivesStage.PLANNING
    runner.run_pending()
    assert vm.stage is ArchivesStage.READY


def test_plan_with_archives_to_extract_is_ready() -> None:
    vm, _runner = _planned(FakePlanner(), extract=2)

    assert vm.stage is ArchivesStage.READY
    assert vm.plan is not None
    assert vm.plan.to_extract == 2


def test_plan_without_archives_to_extract_is_nothing() -> None:
    vm, _runner = _planned(FakePlanner(), extract=0)

    assert vm.stage is ArchivesStage.NOTHING


def test_plan_uses_the_roots_given_by_the_callable() -> None:
    planner = FakePlanner(plan_result=_plan(1))
    vm, runner, _ = _vm(planner)

    vm.start_plan()
    runner.run_pending()

    assert planner.plan_roots == [(ROOT,)]


def test_planning_error_gives_error_with_the_class_name_only() -> None:
    planner = FakePlanner(plan_error=ArchiveCorruptError("/synthetic/secret-name.zip"))
    vm, runner, _ = _vm(planner)

    vm.start_plan()
    runner.run_pending()

    assert vm.stage is ArchivesStage.ERROR
    assert vm.error == "ArchiveCorruptError"
    assert "secret" not in (vm.error or "")


def test_extract_runs_the_plan_and_ends_done_with_the_summary() -> None:
    planner = FakePlanner(summary_result=_summary())
    vm, runner = _planned(planner)
    planned = vm.plan

    vm.extract()
    assert vm.stage is ArchivesStage.EXTRACTING
    runner.run_pending()

    assert vm.stage is ArchivesStage.DONE
    assert planner.extract_calls == [planned]
    assert vm.summary == _summary()


def test_extract_does_nothing_unless_the_plan_is_ready() -> None:
    planner = FakePlanner(plan_result=_plan(0))
    vm, runner, _ = _vm(planner)
    vm.start_plan()
    runner.run_pending()

    vm.extract()

    assert vm.stage is ArchivesStage.NOTHING
    assert planner.extract_calls == []


def test_cancel_sets_the_flag_the_planner_sees() -> None:
    planner = FakePlanner(summary_result=_summary(cancelled=True))
    vm, runner = _planned(planner)
    vm.extract()

    vm.cancel()
    runner.run_pending()

    assert planner.cancel_answers == [True]
    assert vm.stage is ArchivesStage.DONE


def test_extraction_without_cancel_sees_no_flag() -> None:
    planner = FakePlanner(summary_result=_summary())
    vm, runner = _planned(planner)

    vm.extract()
    runner.run_pending()

    assert planner.cancel_answers == [False]


def test_progress_is_the_latest_report() -> None:
    first = ArchiveProgress(done=0, total=2, path=ROOT / "a.zip")
    last = ArchiveProgress(done=1, total=2, path=ROOT / "b.zip")
    planner = FakePlanner(summary_result=_summary(), progress_events=(first, last))
    vm, runner = _planned(planner)

    assert vm.progress is None
    vm.extract()
    runner.run_pending()

    assert vm.progress == last


def test_extract_error_gives_error_with_the_class_name_only() -> None:
    planner = FakePlanner(extract_error=ArchiveCorruptError("/synthetic/secret.zip"))
    vm, runner = _planned(planner)

    vm.extract()
    runner.run_pending()

    assert vm.stage is ArchivesStage.ERROR
    assert vm.error == "ArchiveCorruptError"
    assert vm.summary is None


def test_check_now_calls_update_now() -> None:
    planner = FakePlanner(plan_result=_plan(1))
    vm, _runner, updates = _vm(planner)

    vm.check_now()

    assert updates == [1]


def test_subscribers_hear_each_stage_change_until_they_unsubscribe() -> None:
    planner = FakePlanner(plan_result=_plan(1))
    vm, runner, _ = _vm(planner)
    heard: list[int] = []
    unsubscribe = vm.subscribe(lambda: heard.append(1))

    vm.start_plan()
    runner.run_pending()
    assert len(heard) == 2  # PLANNING, then READY
    unsubscribe()
    vm.start_plan()
    runner.run_pending()

    assert len(heard) == 2
