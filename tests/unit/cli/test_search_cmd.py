"""``docsearch search`` through the root app on a seeded index (M2-T11)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.search_cmd import _snippet_markup
from docsearch.cli.output import ExitCode
from docsearch.common.paths import app_data_dir
from docsearch.domain.enums import FileKind
from docsearch.search.results_cache import CACHE_FILE_NAME
from tests.unit.cli._support import install_fake_opener, seed_default_index
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

SUMMARY = re.compile(
    r"^Found \d+ results? in \d+\.\d{2} s  \(searched \d+ files, \d+ pages\)$", re.MULTILINE
)


@pytest.fixture(autouse=True)
def fake_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    """Search never opens a viewer; the fake keeps the container away from the real one."""
    install_fake_opener(monkeypatch)


def test_help_lists_the_options(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--help"])

    assert result.exit_code == ExitCode.OK
    for option in ("--folder", "--type", "--exact", "--fuzzy", "--page"):
        assert option in result.stdout


def test_text_output_follows_the_requirements_example(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert SUMMARY.match(lines[0]), lines[0]
    assert "(searched 3 files, 4 pages)" in lines[0]
    assert "D:\\Tai lieu\\2022\\scan_hop_dong.pdf" in result.stdout
    assert "page 1" in result.stdout
    assert "[OCR 91%]" in result.stdout
    assert "Showing 1\u20133 of 3.  Open: docsearch open 1" in result.stdout
    assert "More:" not in result.stdout


def test_ocr_tag_only_on_ocr_hits(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    text_line = next(line for line in result.stdout.splitlines() if "HD_thue_nha_Q7" in line)
    assert "OCR" not in text_line
    assert "[text]" not in result.stdout


def test_snippet_is_highlighted_and_wrapped_in_ellipses(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    snippet_lines = [line for line in result.stdout.splitlines() if line.startswith("    ...")]
    assert snippet_lines
    assert all(line.endswith("...") for line in snippet_lines)
    assert "hợp đồng" in result.stdout


def test_json_output_is_structured_and_pure(runner: CliRunner) -> None:
    folder = seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    payload = json.loads(result.stdout)
    assert payload["total"] == 3
    assert payload["searched_files"] == 3
    assert payload["searched_pages"] == 4
    hits = payload["hits"]
    assert [hit["number"] for hit in hits] == [1, 2, 3]
    ocr_hit = next(hit for hit in hits if hit["source"] == "ocr")
    assert ocr_hit["ocr_confidence"] == 0.91
    assert ocr_hit["unit_label"] == "page"
    assert ocr_hit["highlights"]
    assert str(folder) not in result.stdout


def test_folder_filter_limits_hits(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(
        app, ["--json", "search", "--no-group", "hop dong", "--folder", "D:\\Tai lieu\\2023"]
    )

    payload = json.loads(result.stdout)
    assert [hit["path"] for hit in payload["hits"]] == ["D:\\Tai lieu\\2023\\Mau_hop_dong.docx"]


def test_type_filter_limits_hits(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong", "--type", "docx"])

    payload = json.loads(result.stdout)
    assert [hit["kind"] for hit in payload["hits"]] == [FileKind.DOCX.value]


def test_unknown_type_is_a_usage_error(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--no-group", "hop dong", "--type", "xlsx"])

    assert result.exit_code == ExitCode.USAGE
    assert "--type must be one of" in result.stderr


def test_exact_mode_keeps_accents(runner: CliRunner) -> None:
    seed_default_index()

    with_accents = runner.invoke(app, ["--json", "search", "--no-group", "hợp đồng", "--exact"])
    without_accents = runner.invoke(app, ["--json", "search", "--no-group", "hop dong", "--exact"])

    assert json.loads(with_accents.stdout)["total"] == 2
    unaccented = json.loads(without_accents.stdout)["hits"]
    assert [hit["path"] for hit in unaccented] == ["D:\\Tai lieu\\2022\\scan_hop_dong.pdf"]


def test_no_match_prints_a_short_message(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "khong co tu nay"])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert "Found 0 results" in result.stdout
    assert "No matches." in result.stdout


def test_fuzzy_flag_finds_a_word_with_an_ocr_typo(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop donh", "--fuzzy"])

    assert result.exit_code == ExitCode.OK
    assert "scan_hop_dong.pdf" in result.stdout


def test_exact_and_fuzzy_together_is_a_usage_error(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--no-group", "hop dong", "--exact", "--fuzzy"])

    assert result.exit_code == ExitCode.USAGE
    assert "not both" in result.stderr


def test_empty_query_is_a_usage_error(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "   "])

    assert result.exit_code == ExitCode.USAGE
    assert "nothing to search for" in result.stderr


def test_page_zero_is_rejected_by_the_parser(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--no-group", "hop dong", "--page", "0"])

    assert result.exit_code == ExitCode.USAGE


def test_paging_shows_more_and_second_page(runner: CliRunner) -> None:
    pages = [make_page(number, f"hop dong so {number}") for number in range(1, 13)]
    seed_default_index(pages=pages)

    first = runner.invoke(app, ["search", "--no-group", "hop dong"])
    second = runner.invoke(app, ["search", "--no-group", "hop dong", "--page", "2"])

    assert "Showing 1\u201310 of 15.  Open: docsearch open 1   More: --page 2" in first.stdout
    assert "Showing 11\u201315 of 15.  Open: docsearch open 1" in second.stdout
    assert "More:" not in second.stdout
    numbers = [int(match) for match in re.findall(r"^\s*(\d+)\. ", second.stdout, re.MULTILINE)]
    assert numbers == [11, 12, 13, 14, 15]


def test_page_beyond_the_end_says_so(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["search", "--no-group", "hop dong", "--page", "5"])

    assert result.exit_code == ExitCode.OK
    assert "No results on this page." in result.stdout


def test_search_saves_last_results_without_snippet_text(runner: CliRunner) -> None:
    seed_default_index()

    runner.invoke(app, ["search", "--no-group", "hop dong"])

    saved = (app_data_dir() / CACHE_FILE_NAME).read_text(encoding="utf-8")
    assert "HD_thue_nha_Q7" in saved
    assert "thuê" not in saved
    assert "Bên" not in saved


def test_empty_index_gives_zero_results(runner: CliRunner) -> None:
    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert "Found 0 results" in result.stdout
    assert "(searched 0 files, 0 pages)" in result.stdout


def test_unreadable_index_is_reported(runner: CliRunner) -> None:
    folder = app_data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.db").write_bytes(b"not a database at all")

    result = runner.invoke(app, ["search", "--no-group", "hop dong"])

    assert result.exit_code == ExitCode.FAILURE
    assert result.stderr.startswith("error: ")


def test_snippet_markup_highlights_and_escapes() -> None:
    text = "Bên A " + "hợp đồng" + " [red]x"
    start = text.index("hợp đồng")

    markup = _snippet_markup(text, [(start, start + len("hợp đồng"))])

    assert markup == "Bên A [bold yellow]hợp đồng[/bold yellow] \\[red]x"


def test_snippet_markup_keeps_offsets_after_line_breaks() -> None:
    markup = _snippet_markup("a\nb\thop", [(4, 6)])

    assert markup == "a b [bold yellow]ho[/bold yellow]p"


def test_snippet_markup_skips_bad_highlight_ranges() -> None:
    markup = _snippet_markup("abc", [(2, 1), (5, 9)])

    assert markup == "abc"


def test_snippet_carries_the_matching_text(runner: CliRunner) -> None:
    seed_default_index()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong"])

    payload = json.loads(result.stdout)
    snippets = [hit["snippet"] for hit in payload["hits"]]
    assert any("hợp đồng" in snippet for snippet in snippets)


def test_rows_added_to_the_index_show_in_counts_and_hits(runner: CliRunner) -> None:
    seed_default_index()
    conn = open_index(app_data_dir())
    try:
        add_file(
            conn,
            Path("D:\\Tai lieu\\Hóa đơn\\hop dong moi.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2025, 1, 1),
            pages=[make_page(1, "hop dong moi")],
        )
    finally:
        conn.close()

    result = runner.invoke(app, ["--json", "search", "--no-group", "hop dong"])

    payload = json.loads(result.stdout)
    assert payload["searched_files"] == 4
    assert any("Hóa đơn" in hit["path"] for hit in payload["hits"])
