"""``docsearch search`` options and browse through the root app on a seeded index (M11-T05).

All names and text are invented. Page texts use words that appear nowhere else in the output, so
``--no-snippets`` can be checked by looking for them. Modified dates are fixed local days.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import app_data_dir
from docsearch.domain.enums import FileKind
from tests.unit.cli._support import FakeOpener, install_fake_opener
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

ROOT = Path("D:\\Mau")
# name, kind, modified (year, month, day), page text
_FILES: tuple[tuple[str, FileKind, tuple[int, int, int], str], ...] = (
    ("cu_2022.pdf", FileKind.PDF, (2022, 3, 10), "hop dong bravo"),
    ("thang_06.pdf", FileKind.PDF, (2024, 6, 10), "hop dong kho charlie"),
    ("moi_2025.docx", FileKind.DOCX, (2025, 2, 10), "hop dong delta"),
    ("ban_09.pdf", FileKind.PDF, (2024, 9, 10), "ban bien echo"),
    ("tom_tat.pdf", FileKind.PDF, (2024, 1, 15), "tomtat hopdongtrongnam foxtrot"),
)
PAGE_WORDS = ("bravo", "charlie", "delta", "echo", "foxtrot", "kho", "tomtat", "hopdongtrongnam")


def _path(name: str) -> str:
    return str(ROOT / name)


def _seed(root: Path = ROOT) -> None:
    conn = open_index(app_data_dir())
    try:
        for name, kind, (year, month, day), text in _FILES:
            add_file(
                conn,
                root / name,
                kind=kind,
                mtime_ns=local_ns(year, month, day),
                pages=[make_page(1, text)],
                root=root,
            )
    finally:
        conn.close()


def _order(stdout: str, names: list[str]) -> list[str]:
    """The names that appear in ``stdout``, in the order they appear."""
    present = [name for name in names if name in stdout]
    return sorted(present, key=stdout.index)


@pytest.fixture(autouse=True)
def fake_opener(monkeypatch: pytest.MonkeyPatch) -> FakeOpener:
    """Search and browse never open a viewer; the fake keeps the container away from it."""
    return install_fake_opener(monkeypatch)


def test_help_lists_the_new_options(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--help"])

    assert result.exit_code == ExitCode.OK
    for text in ("--match", "--sort", "--limit", "--no-snippets", "contains", "newest"):
        assert text in result.stdout


def test_match_any_finds_either_word(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", "kho echo", "--match", "any"])

    assert result.exit_code == ExitCode.OK
    assert sorted(_order(result.stdout, ["thang_06.pdf", "ban_09.pdf", "cu_2022.pdf"])) == [
        "ban_09.pdf",
        "thang_06.pdf",
    ]


def test_match_contains_finds_part_of_a_word(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", "hopdong", "--match", "contains"])

    assert result.exit_code == ExitCode.OK
    assert "tom_tat.pdf" in result.stdout
    assert "thang_06.pdf" not in result.stdout


@pytest.mark.parametrize(
    "args",
    [
        ["--match", "bogus"],
        ["--sort", "random"],
        ["--limit", "0"],
        ["--limit", "101"],
    ],
)
def test_bad_option_values_exit_2(runner: CliRunner, args: list[str]) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", "hop dong", *args])

    assert result.exit_code == ExitCode.USAGE


def test_contains_with_exact_exits_2_with_the_plain_message(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(
        app, ["search", "--no-group", "hopdong", "--match", "contains", "--exact"]
    )

    assert result.exit_code == ExitCode.USAGE
    assert "cannot be combined with exact accents" in result.stderr


def test_sort_newest_orders_by_modified_date(runner: CliRunner) -> None:
    _seed()
    names = ["cu_2022.pdf", "thang_06.pdf", "moi_2025.docx"]

    flat = runner.invoke(app, ["search", "--no-group", "hop dong", "--sort", "newest"])
    grouped = runner.invoke(app, ["search", "hop dong", "--sort", "newest"])
    oldest = runner.invoke(app, ["search", "--no-group", "hop dong", "--sort", "oldest"])

    assert flat.exit_code == ExitCode.OK
    assert _order(flat.stdout, names) == ["moi_2025.docx", "thang_06.pdf", "cu_2022.pdf"]
    assert _order(grouped.stdout, names) == ["moi_2025.docx", "thang_06.pdf", "cu_2022.pdf"]
    assert _order(oldest.stdout, names) == ["cu_2022.pdf", "thang_06.pdf", "moi_2025.docx"]


def test_limit_sets_the_page_size(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", "hop dong", "--limit", "1"])

    assert result.exit_code == ExitCode.OK
    assert "Showing 1\u20131 of 3.  Open: docsearch open 1   More: --page 2" in result.stdout
    numbers = re.findall(r"^\s*(\d+)\. ", result.stdout, re.MULTILINE)
    assert numbers == ["1"]


def test_no_snippets_prints_no_document_text(runner: CliRunner) -> None:
    _seed()

    flat = runner.invoke(app, ["search", "--no-group", "hop dong", "--no-snippets"])
    grouped = runner.invoke(app, ["search", "hop dong", "--no-snippets"])

    for result in (flat, grouped):
        assert result.exit_code == ExitCode.OK
        assert not any(word in result.stdout for word in PAGE_WORDS)
        assert "..." not in result.stdout
    assert _path("thang_06.pdf") in flat.stdout
    assert _path("thang_06.pdf") in grouped.stdout


def test_no_snippets_json_has_null_snippets_and_no_highlights(runner: CliRunner) -> None:
    _seed()

    flat = runner.invoke(app, ["--json", "search", "--no-group", "hop dong", "--no-snippets"])
    grouped = runner.invoke(app, ["--json", "search", "hop dong", "--no-snippets"])

    flat_hits = json.loads(flat.stdout)["hits"]
    grouped_hits = [hit for file in json.loads(grouped.stdout)["files"] for hit in file["hits"]]
    assert flat_hits and grouped_hits
    for hit in flat_hits + grouped_hits:
        assert hit["snippet"] is None
        assert hit["highlights"] == []
    assert _path("thang_06.pdf") in [hit["path"] for hit in flat_hits]
    assert _path("thang_06.pdf") in [hit["path"] for hit in grouped_hits]
    assert not any(word in flat.stdout for word in PAGE_WORDS)
    assert not any(word in grouped.stdout for word in PAGE_WORDS)


def test_options_line_only_when_not_default(runner: CliRunner) -> None:
    _seed()

    default = runner.invoke(app, ["search", "--no-group", "hop dong"])
    changed = runner.invoke(
        app, ["search", "--no-group", "kho echo", "--match", "any", "--sort", "newest"]
    )

    assert "Options:" not in default.stdout
    assert "Options: any word \u00b7 newest first" in changed.stdout.splitlines()


def test_options_line_shows_the_dates_used(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", "hop dong year:2024"])

    assert result.exit_code == ExitCode.OK
    assert "Options: modified 2024-01-01 \u2013 2024-12-31" in result.stdout.splitlines()


def test_browse_by_type_lists_files_newest_first(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--type", "pdf"])

    assert result.exit_code == ExitCode.OK
    assert "browse" in result.stdout.splitlines()[0]
    assert _order(
        result.stdout, ["cu_2022.pdf", "thang_06.pdf", "ban_09.pdf", "tom_tat.pdf", "moi_2025.docx"]
    ) == ["ban_09.pdf", "thang_06.pdf", "tom_tat.pdf", "cu_2022.pdf"]
    assert "moi_2025.docx" not in result.stdout
    assert "modified 2024-09-10" in result.stdout


def test_browse_inline_period(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "year:2024"])

    assert result.exit_code == ExitCode.OK
    assert _order(result.stdout, ["thang_06.pdf", "ban_09.pdf", "tom_tat.pdf"]) == [
        "ban_09.pdf",
        "thang_06.pdf",
        "tom_tat.pdf",
    ]
    assert "cu_2022.pdf" not in result.stdout
    assert "moi_2025.docx" not in result.stdout


def test_browse_with_no_files_says_so(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search", "year:1999"])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert "No files match these filters." in result.stdout


def test_browse_json_has_no_text_fields(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["--json", "search", "--type", "pdf"])

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert set(payload) == {
        "schema_version",
        "view",
        "query",
        "browse",
        "total_files",
        "page",
        "page_size",
        "elapsed_seconds",
        "searched_files",
        "searched_pages",
        "sort",
        "files",
    }
    assert payload["browse"] is True
    assert payload["total_files"] == 4
    assert payload["sort"] == "newest"
    first = payload["files"][0]
    assert set(first) == {"number", "path", "file_name", "folder", "kind", "modified", "page_count"}
    assert first == {
        "number": 1,
        "path": _path("ban_09.pdf"),
        "file_name": "ban_09.pdf",
        "folder": str(ROOT),
        "kind": "pdf",
        "modified": "2024-09-10",
        "page_count": 1,
    }


def test_browse_then_open_1_opens_the_newest_file(
    runner: CliRunner, tmp_path: Path, fake_opener: FakeOpener
) -> None:
    _seed(tmp_path)
    newest = tmp_path / "ban_09.pdf"
    newest.write_bytes(b"%PDF-1.4 synthetic")

    browse = runner.invoke(app, ["search", "--type", "pdf"])
    opened = runner.invoke(app, ["open", "1"])

    assert browse.exit_code == ExitCode.OK
    assert opened.exit_code == ExitCode.OK
    assert fake_opener.opened == [(newest, 1)]


@pytest.mark.parametrize("args", [["--match", "any"], ["--exact"], ["--fuzzy"]])
def test_browse_with_match_or_exact_exits_2(runner: CliRunner, args: list[str]) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--type", "pdf", *args])

    assert result.exit_code == ExitCode.USAGE
    assert "need words to search for" in result.stderr


def test_no_query_no_filter_still_exits_2(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(app, ["search"])

    assert result.exit_code == ExitCode.USAGE
    assert "nothing to search for" in result.stderr


def _json_query(runner: CliRunner, *args: str) -> tuple[int, dict[str, object]]:
    result = runner.invoke(app, ["--json", "search", *args])
    payload: dict[str, object] = json.loads(result.stdout) if result.stdout.strip() else {}
    query = payload.get("query", {})
    assert isinstance(query, dict)
    return result.exit_code, query


def test_default_match_is_phrase_in_json(runner: CliRunner) -> None:
    _seed()

    exit_code, query = _json_query(runner, "--no-group", "hop dong")

    assert exit_code == ExitCode.OK
    assert query["match"] == "phrase"


def test_default_phrase_does_not_find_words_apart(runner: CliRunner) -> None:
    _seed()

    default = runner.invoke(app, ["search", "--no-group", "bravo hop"])
    all_words = runner.invoke(app, ["search", "--no-group", "bravo hop", "--match", "all"])

    assert default.exit_code == ExitCode.NO_RESULTS
    assert "cu_2022.pdf" not in default.stdout
    assert all_words.exit_code == ExitCode.OK
    assert "cu_2022.pdf" in all_words.stdout


def test_fuzzy_alone_means_all_words(runner: CliRunner) -> None:
    _seed()

    exit_code, query = _json_query(runner, "--no-group", "hop dong", "--fuzzy")

    assert exit_code == ExitCode.OK
    assert query["match"] == "all"
    assert query["mode"] == "fuzzy"


def test_fuzzy_with_phrase_exits_2(runner: CliRunner) -> None:
    _seed()

    result = runner.invoke(
        app, ["search", "--no-group", "hop dong", "--fuzzy", "--match", "phrase"]
    )

    assert result.exit_code == ExitCode.USAGE


def test_browse_without_match_still_works_and_reports_all(runner: CliRunner) -> None:
    _seed()

    exit_code, query = _json_query(runner, "--type", "pdf")

    assert exit_code == ExitCode.OK
    assert query["match"] == "all"


@pytest.mark.parametrize("words", ["Hợp Đồng", "HỢP ĐỒNG", "Hop Dong", "hop dong", "hợp dong"])
def test_default_finds_the_words_together_in_any_case_or_accent(
    runner: CliRunner, words: str
) -> None:
    _seed()

    result = runner.invoke(app, ["search", "--no-group", words])

    assert result.exit_code == ExitCode.OK
    assert "cu_2022.pdf" in result.stdout
