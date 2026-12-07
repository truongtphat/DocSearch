"""``docsearch extract-archives`` through the root app, over a fake archive service (M9-T09).

The fake service records every call, so the tests can show that a dry run never reaches
``extract`` and that a declined prompt writes nothing. Paths are synthetic.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands import extract_archives_cmd
from docsearch.cli.output import ExitCode
from docsearch.common.errors import ConfigError
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
    PlanAction,
    PlannedArchive,
)
from docsearch.domain.enums import ArchiveKind, FailureReason


@dataclass
class FakeSettings:
    roots: tuple[Path, ...] = ()


@dataclass
class FakeArchives:
    plan_result: ArchivePlan
    summary_result: ArchiveRunSummary
    plan_calls: list[Sequence[Path] | None] = field(default_factory=list)
    extract_calls: list[ArchivePlan] = field(default_factory=list)
    plan_error: Exception | None = None

    def plan(self, roots: Sequence[Path] | None = None) -> ArchivePlan:
        self.plan_calls.append(roots)
        if self.plan_error is not None:
            raise self.plan_error
        return self.plan_result

    def extract(
        self,
        plan: ArchivePlan,
        *,
        progress: Callable[[ArchiveProgress], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> ArchiveRunSummary:
        self.extract_calls.append(plan)
        if progress is not None:
            for index, item in enumerate(plan.items[:2]):
                progress(ArchiveProgress(done=index, total=2, path=item.path))
        return self.summary_result


@dataclass
class FakeContainer:
    settings: FakeSettings
    archives: FakeArchives


def _item(folder: Path, name: str, action: PlanAction, size: int = 1024 * 1024) -> PlannedArchive:
    path = folder / name
    return PlannedArchive(
        path=path,
        kind=ArchiveKind.ZIP,
        size=size,
        mtime_ns=0,
        target=folder / f"{path.stem}_extracted",
        action=action,
    )


def _plan(folder: Path, *, extract: int = 2) -> ArchivePlan:
    items = [_item(folder, f"archive_{n}.zip", PlanAction.EXTRACT) for n in range(extract)]
    items.append(_item(folder, "already.zip", PlanAction.SKIP_DONE))
    return ArchivePlan(items=tuple(items), unreadable=0)


def _summary(
    *, extracted: int = 2, failed: dict[FailureReason, int] | None = None
) -> ArchiveRunSummary:
    return ArchiveRunSummary(
        extracted=extracted,
        skipped_done=1,
        skipped_target_exists=0,
        changed=0,
        failed=failed or {},
        files_written=7,
        bytes_written=3 * 1024 * 1024,
        nested=1,
        too_deep=0,
        cancelled=False,
    )


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeArchives:
    """Install a fake container with two archives to extract, one already done."""
    archives = FakeArchives(plan_result=_plan(tmp_path / "docs"), summary_result=_summary())
    container = FakeContainer(
        settings=FakeSettings(roots=(tmp_path / "configured",)), archives=archives
    )
    monkeypatch.setattr(extract_archives_cmd, "load_container", lambda ctx: container)
    return archives


def test_help_names_roots_and_flags(runner: CliRunner) -> None:
    result = runner.invoke(
        app, ["extract-archives", "--help"], env={"COLUMNS": "200", "TERM": "dumb"}
    )

    assert result.exit_code == ExitCode.OK
    assert "ROOTS" in result.stdout
    assert "--dry-run" in result.stdout
    assert "--yes" in result.stdout


def test_plan_table_and_footer_are_printed(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["extract-archives", "--dry-run", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.OK
    assert "to extract" in result.stdout
    assert "already extracted" in result.stdout
    assert "folder with the same name exists" in result.stdout
    assert "changed since extracted" in result.stdout
    assert "Total size to extract: 2.0 MB" in result.stdout
    assert "Nothing is overwritten and the archives are not changed." in result.stdout


def test_dry_run_plans_but_never_extracts(runner: CliRunner, fake: FakeArchives) -> None:
    folder = fake.plan_result.items[0].path.parent

    result = runner.invoke(app, ["extract-archives", "--dry-run", str(folder)])

    assert result.exit_code == ExitCode.OK
    assert fake.plan_calls == [(folder,)]
    assert fake.extract_calls == []
    for item in fake.plan_result.items[:2]:
        assert f"{item.path.as_posix()} → {item.target.as_posix()}" in result.stdout
    assert "Extract 2 archives?" not in result.stdout


def test_default_roots_come_from_config(
    runner: CliRunner, fake: FakeArchives, tmp_path: Path
) -> None:
    result = runner.invoke(app, ["extract-archives", "--dry-run"])

    assert result.exit_code == ExitCode.OK
    assert fake.plan_calls == [(tmp_path / "configured",)]


def test_declined_prompt_extracts_nothing(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["extract-archives", str(fake.plan_result.items[0].path.parent)], input="n\n"
    )

    assert result.exit_code == ExitCode.OK
    assert "Extract 2 archives?" in result.stdout
    assert "Cancelled." in result.stdout
    assert fake.extract_calls == []


def test_confirmed_prompt_extracts_the_plan(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["extract-archives", str(fake.plan_result.items[0].path.parent)], input="y\n"
    )

    assert result.exit_code == ExitCode.OK
    assert len(fake.extract_calls) == 1
    assert fake.extract_calls[0] is fake.plan_result
    assert "Extracted" in result.stdout


def test_yes_skips_the_prompt(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.OK
    assert "Extract 2 archives?" not in result.stdout
    assert len(fake.extract_calls) == 1


def test_summary_shows_counts_and_failed_reasons(runner: CliRunner, fake: FakeArchives) -> None:
    fake.summary_result = _summary(
        failed={FailureReason.ARCHIVE_ENCRYPTED: 2, FailureReason.DISK_FULL: 0}
    )

    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert "Files written" in result.stdout
    assert "Nested archives extracted" in result.stdout
    assert "archive_encrypted" in result.stdout
    assert "disk_full" not in result.stdout
    assert "Run `docsearch index` to make the extracted documents searchable." in result.stdout


def test_exit_1_when_an_archive_failed(runner: CliRunner, fake: FakeArchives) -> None:
    fake.summary_result = _summary(failed={FailureReason.ARCHIVE_CORRUPT: 1})

    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.FAILURE


def test_exit_0_when_nothing_failed(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.OK


def test_nothing_to_extract_exits_0(runner: CliRunner, fake: FakeArchives, tmp_path: Path) -> None:
    fake.plan_result = _plan(tmp_path / "docs", extract=0)

    result = runner.invoke(app, ["extract-archives", "--yes", str(tmp_path / "docs")])

    assert result.exit_code == ExitCode.OK
    assert "Nothing to extract." in result.stdout
    assert fake.extract_calls == []


def test_no_roots_is_a_usage_error(
    runner: CliRunner, fake: FakeArchives, monkeypatch: pytest.MonkeyPatch
) -> None:
    container = FakeContainer(settings=FakeSettings(roots=()), archives=fake)
    monkeypatch.setattr(extract_archives_cmd, "load_container", lambda ctx: container)

    result = runner.invoke(app, ["extract-archives"])

    assert result.exit_code == ExitCode.USAGE
    assert "no roots" in result.stderr
    assert fake.plan_calls == []


def test_config_error_from_plan_maps_to_exit_3(runner: CliRunner, fake: FakeArchives) -> None:
    fake.plan_error = ConfigError("bad archive limits")

    result = runner.invoke(
        app, ["extract-archives", "--dry-run", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.CONFIG
    assert "bad archive limits" in result.stderr


def test_json_without_yes_is_a_usage_error(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["--json", "extract-archives", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""
    assert fake.extract_calls == []


def test_json_dry_run_prints_plan_only(runner: CliRunner, fake: FakeArchives) -> None:
    result = runner.invoke(
        app, ["--json", "extract-archives", "--dry-run", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert set(payload) == {"plan"}
    assert payload["plan"]["to_extract"] == 2
    assert payload["plan"]["counts"]["extract"] == 2
    assert fake.extract_calls == []


def test_json_with_yes_prints_plan_and_summary(runner: CliRunner, fake: FakeArchives) -> None:
    fake.summary_result = _summary(failed={FailureReason.ARCHIVE_ENCRYPTED: 1})

    result = runner.invoke(
        app, ["--json", "extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.FAILURE
    payload = json.loads(result.stdout)
    assert set(payload) == {"plan", "summary"}
    assert payload["summary"]["extracted"] == 2
    assert payload["summary"]["failed"] == {"archive_encrypted": 1}
    assert str(fake.plan_result.items[0].path) not in result.stdout


def test_progress_is_not_shown_when_stderr_is_not_a_terminal(
    runner: CliRunner, fake: FakeArchives
) -> None:
    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert "\r[" not in result.stderr
    assert "\r" not in result.stdout


def test_progress_line_on_terminal(
    runner: CliRunner, fake: FakeArchives, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(extract_archives_cmd, "_show_progress", lambda cli: True)

    result = runner.invoke(
        app, ["extract-archives", "--yes", str(fake.plan_result.items[0].path.parent)]
    )

    assert result.exit_code == ExitCode.OK
    assert "\r[1/2] " in result.stderr
    assert "\r[2/2] " in result.stderr
    assert "\r" not in result.stdout
