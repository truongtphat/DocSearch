"""``docsearch accuracy-report`` through the root app on a generated corpus (M6-T06).

The corpus is generated (set A, text PDFs), indexed into the app data folder of the test, and its
generated golden list sits at the set root, as a real golden list does.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions, dump_golden
from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import app_data_dir, db_path
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.pdf_gen import generate_set_a
from tests.accuracy.golden_support import index_folder

SET_COUNT = 30
GOLDEN_NAME = "golden.toml"
IMPOSSIBLE_ID = "impossible-001"


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Set A generated and indexed once for the module, with its golden list beside it.

    Returns the set root and the index file. Each test copies the index into its own app data
    folder, so indexing runs once instead of once per test.
    """
    base = tmp_path_factory.mktemp("accuracy-cli")
    root = base / "set_a"
    generate_set_a(root, count=SET_COUNT)
    dump_golden(build_golden(root), root / GOLDEN_NAME)
    index_file = base / "index.db"
    index_folder(root, index_file)
    return root, index_file


@pytest.fixture
def set_root(corpus: tuple[Path, Path]) -> Path:
    """The generated set, with the index copied into this test's app data folder."""
    root, index_file = corpus
    shutil.copyfile(index_file, db_path())
    return root


def _golden(root: Path) -> Path:
    return root / GOLDEN_NAME


def _out(tmp_path: Path) -> Path:
    return tmp_path / "out"


def _load_json(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _verdict_passed(report: dict[str, object], name: str) -> bool:
    verdicts = report["verdicts"]
    assert isinstance(verdicts, list)
    matches = [v for v in verdicts if v["name"] == name]
    assert len(matches) == 1, f"expected one verdict named {name!r}"
    return bool(matches[0]["passed"])


def _write_impossible_golden(root: Path) -> Path:
    """The generated list plus one query that expects a file the set does not contain."""
    queries = build_golden(root)
    impossible = GoldenQuery(
        id=IMPOSSIBLE_ID,
        query=queries[0].query,
        expect=(Location(file="no-such-folder/missing.pdf", page=1),),
        must_not=(),
        options=QueryOptions(),
        tags=frozenset(),
        author="generated",
    )
    path = root / "impossible.toml"
    dump_golden([*queries, impossible], path)
    return path


def test_generated_golden_list_meets_every_target(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    out = _out(tmp_path)

    result = runner.invoke(app, ["accuracy-report", str(_golden(set_root)), "--out", str(out)])

    assert result.exit_code == ExitCode.OK, result.stdout
    assert (out / "accuracy.json").is_file()
    assert (out / "accuracy.md").is_file()
    assert "PASS Recall" in result.stdout
    report = _load_json(out / "accuracy.json")
    assert _verdict_passed(report, "Recall")
    assert _verdict_passed(report, "Page accuracy")
    assert report["title"] == "DocSearch accuracy report"


def test_console_summary_has_counts_and_no_snippets(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    result = runner.invoke(
        app, ["accuracy-report", str(_golden(set_root)), "--out", str(_out(tmp_path))]
    )

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    assert "Accuracy: 3 of 3 targets met" in result.stdout
    assert "Queries: " in result.stdout
    assert not [line for line in result.stdout.splitlines() if line.startswith("    ...")]


def test_impossible_expectation_exits_1_and_names_the_query(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    out = _out(tmp_path)
    golden = _write_impossible_golden(set_root)

    result = runner.invoke(app, ["accuracy-report", str(golden), "--out", str(out)])

    assert result.exit_code == ExitCode.FAILURE
    assert "FAIL Recall" in result.stdout
    assert IMPOSSIBLE_ID in result.stdout
    report = _load_json(out / "accuracy.json")
    assert not _verdict_passed(report, "Recall")


def test_malformed_golden_exits_2_and_names_the_field(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    out = _out(tmp_path)
    bad = set_root / "bad.toml"
    bad.write_text(
        "\n".join(
            [
                "[[query]]",
                'id = "bad-001"',
                'query = "hop dong"',
                "tags = []",
                'author = "generated"',
                'options = { type = "epub" }',
                'expect = [ { file = "a.pdf", page = 1 } ]',
                "must_not = []",
                "",
            ]
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["accuracy-report", str(bad), "--out", str(out)])

    assert result.exit_code == ExitCode.USAGE
    assert "options.type" in result.stderr
    assert "Traceback" not in result.stderr
    assert not (out / "accuracy.json").exists()


def test_missing_golden_file_exits_2(runner: CliRunner, set_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["accuracy-report", str(set_root / "absent.toml"), "--out", str(_out(tmp_path))],
    )

    assert result.exit_code == ExitCode.USAGE
    assert "cannot read the golden file" in result.stderr


def test_broken_config_exits_3(runner: CliRunner, set_root: Path, tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text("this is = = not toml\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "--config",
            str(config),
            "accuracy-report",
            str(_golden(set_root)),
            "--out",
            str(_out(tmp_path)),
        ],
    )

    assert result.exit_code == ExitCode.CONFIG


def test_json_output_parses_and_lists_verdicts(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    result = runner.invoke(
        app,
        ["accuracy-report", str(_golden(set_root)), "--out", str(_out(tmp_path)), "--json"],
    )

    assert result.exit_code == ExitCode.OK, result.stderr
    data = json.loads(result.stdout)
    assert data["passed"] is True
    assert [v["name"] for v in data["verdicts"]] == [
        "Recall",
        "Page accuracy",
        "Must-not violations",
    ]
    assert data["failed_ids"] == []
    assert data["queries"] > 0
    assert data["json_path"].endswith("accuracy.json")


def test_running_twice_overwrites_the_reports(
    runner: CliRunner, set_root: Path, tmp_path: Path
) -> None:
    out = _out(tmp_path)
    out.mkdir()
    (out / "accuracy.json").write_text("stale garbage", encoding="utf-8")
    (out / "accuracy.md").write_text("stale garbage", encoding="utf-8")
    args = ["accuracy-report", str(_golden(set_root)), "--out", str(out)]

    first = runner.invoke(app, args)
    second = runner.invoke(app, args)

    assert first.exit_code == ExitCode.OK
    assert second.exit_code == ExitCode.OK
    report = _load_json(out / "accuracy.json")
    assert report["verdicts"]
    assert "stale garbage" not in (out / "accuracy.md").read_text(encoding="utf-8")


def test_default_out_is_the_app_data_reports_folder(
    runner: CliRunner, set_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty_cwd = tmp_path / "cwd"
    empty_cwd.mkdir()
    monkeypatch.chdir(empty_cwd)

    result = runner.invoke(app, ["accuracy-report", str(_golden(set_root))])

    assert result.exit_code == ExitCode.OK
    assert (app_data_dir() / "reports" / "accuracy.json").is_file()


def test_default_out_is_reports_real_when_that_folder_exists(
    runner: CliRunner, set_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cwd = tmp_path / "cwd"
    real = cwd / "reports" / "real"
    real.mkdir(parents=True)
    monkeypatch.chdir(cwd)

    result = runner.invoke(app, ["accuracy-report", str(_golden(set_root))])

    assert result.exit_code == ExitCode.OK
    assert (real / "accuracy.md").is_file()
