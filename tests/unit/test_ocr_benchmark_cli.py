# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests of the OCR benchmark (M3-T05): grid, aggregation, reports, set B data and the CLI.

No Tesseract is run here: the OCR function is a fake, so these tests run in every check.
"""

from __future__ import annotations

import importlib.util
import json
import time
from pathlib import Path
from types import ModuleType

import pymupdf
import pytest

from docsearch.ocr.base import OcrUnavailableError
from docsearch_testkit.ocr_bench.cli import main
from docsearch_testkit.ocr_bench.corpus import (
    BenchDataError,
    real_data_folder,
    set_b_cases,
)
from docsearch_testkit.ocr_bench.engines import (
    TessdataFolders,
    _write_preprocessed_pdf,
    default_tessdata,
)
from docsearch_testkit.ocr_bench.grid import (
    ENGINE_PYMUPDF,
    ENGINE_TESSERACT,
    PROFILES,
    Measurement,
    OcrConfig,
    PageCase,
    build_grid,
    recommend,
    summarize,
)
from docsearch_testkit.ocr_bench.memory import PeakMemory
from docsearch_testkit.ocr_bench.report import json_report, markdown_report
from docsearch_testkit.ocr_bench.runner import OcrFn, run_grid
from docsearch_testkit.truth import read_truth

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ocr_benchmark.py"
MB = 1024 * 1024
FICTION_TEXT = "Hop dong mau so 1"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ocr_benchmark_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _measurement(profile: str, config: OcrConfig, cer: float, seconds: float) -> Measurement:
    return Measurement(profile, config, cer, cer, seconds, 1.0)


def _fake_truth_ocr(cases: list[PageCase], wrong: frozenset[OcrConfig]) -> OcrFn:
    """A fake OCR that returns the true text, except for the configurations in ``wrong``."""
    truth = {(case.pdf, case.page): case.truth for case in cases}

    def ocr(config: OcrConfig, pdf: Path, page: int) -> str:
        text = truth[(pdf, page)]
        return text[:-1] if config in wrong else text

    return ocr


def _make_text_pdf(path: Path, pages: list[str]) -> None:
    document = pymupdf.open()
    try:
        for text in pages:
            page = document.new_page()
            page.insert_text((72, 72), text)
        path.parent.mkdir(parents=True, exist_ok=True)
        document.save(str(path))
    finally:
        document.close()


def test_grid_covers_every_dimension_once() -> None:
    grid = build_grid()
    assert len(grid) == 18
    assert len(set(grid)) == 18
    assert {config.dpi for config in grid} == {200, 300, 400}
    assert {config.model for config in grid} == {"fast", "best"}
    assert {config.engine for config in grid} == {ENGINE_PYMUPDF, ENGINE_TESSERACT}
    assert {config.preprocess for config in grid} == {False, True}


def test_preprocessing_is_measured_with_tesseract_only() -> None:
    grid = build_grid()
    preprocessed = [config for config in grid if config.preprocess]
    assert preprocessed
    assert all(config.engine == ENGINE_TESSERACT for config in preprocessed)


def test_grid_quick_dpi_selects_only_the_given_dpi() -> None:
    grid = build_grid(dpis=(300,))
    assert {config.dpi for config in grid} == {300}
    assert len(grid) == 6


def test_summaries_average_pages_and_keep_peak_memory() -> None:
    config = build_grid(dpis=(300,), models=("fast",))[0]
    measurements = [
        Measurement("clean_300", config, 0.02, 0.01, 2.0, 10.0),
        Measurement("clean_300", config, 0.04, 0.03, 4.0, 30.0),
    ]
    [summary] = summarize(measurements)
    assert summary.pages == 2
    assert summary.cer == pytest.approx(0.03)
    assert summary.cer_no_accent == pytest.approx(0.02)
    assert summary.sec_per_page == pytest.approx(3.0)
    assert summary.peak_mb == pytest.approx(30.0)


def test_recommendation_is_lowest_cer_then_fastest_per_profile() -> None:
    grid = build_grid(dpis=(300,), models=("fast",))
    slow, fast, worse = grid[0], grid[1], grid[2]
    measurements = [
        _measurement("clean_300", slow, 0.010, 9.0),
        _measurement("clean_300", fast, 0.010, 2.0),
        _measurement("clean_300", worse, 0.050, 1.0),
        _measurement("poor_fax", worse, 0.030, 1.0),
        _measurement("poor_fax", slow, 0.040, 1.0),
    ]
    best = recommend(summarize(measurements))
    assert best["clean_300"].config == fast
    assert best["poor_fax"].config == worse


def test_run_grid_scores_every_page_with_every_configuration() -> None:
    truth = "Cong hoa xa hoi chu nghia Viet Nam"
    pdf = Path("never-opened.pdf")
    cases = [PageCase("clean_300", 1, pdf, truth), PageCase("clean_300", 2, pdf, truth)]
    configs = build_grid(dpis=(300,), models=("fast",))
    wrong = frozenset({configs[0]})
    calls: list[OcrConfig] = []
    base = _fake_truth_ocr([PageCase("clean_300", p, pdf, truth) for p in (1, 2)], wrong)

    def counting(config: OcrConfig, path: Path, page: int) -> str:
        calls.append(config)
        return base(config, path, page)

    measurements = run_grid(cases, configs, counting)
    assert len(measurements) == len(cases) * len(configs)
    assert len(calls) == len(measurements)
    first = [m for m in measurements if m.config == configs[0]]
    assert all(m.cer == pytest.approx(1 / len(truth)) for m in first)
    rest = [m for m in measurements if m.config != configs[0]]
    assert all(m.cer == 0.0 and m.cer_no_accent == 0.0 for m in rest)
    assert all(m.seconds >= 0.0 and m.peak_mb >= 0.0 for m in measurements)


def test_ocr_error_stops_the_run() -> None:
    def failing(config: OcrConfig, pdf: Path, page: int) -> str:
        raise OcrUnavailableError("missing")

    case = PageCase("clean_300", 1, Path("x.pdf"), "text")
    with pytest.raises(OcrUnavailableError):
        run_grid([case], build_grid(dpis=(300,), models=("fast",))[:1], failing)


def test_peak_memory_sees_a_large_allocation() -> None:
    with PeakMemory(interval=0.01) as memory:
        block = b"x" * (64 * MB)
        time.sleep(0.05)
        assert len(block) == 64 * MB
    assert memory.peak_delta_mb >= 32.0


def test_markdown_and_json_reports_hold_only_aggregates() -> None:
    grid = build_grid(dpis=(300,), models=("fast",))
    summaries = summarize([_measurement("clean_300", grid[0], 0.01, 1.5)])
    best = recommend(summaries)
    markdown = markdown_report("Set A test", summaries, best)
    assert "| Configuration | Pages | CER | CER no accent | s/page | Peak MB |" in markdown
    assert grid[0].label in markdown
    assert "1.00 %" in markdown
    assert "Recommended: " + grid[0].label in markdown
    payload = json_report("Set A test", summaries, best)
    profiles = payload["profiles"]
    assert isinstance(profiles, dict)
    entry = profiles["clean_300"]
    assert entry["recommended"] == grid[0].label
    assert entry["rows"][0]["pages"] == 1
    assert "path" not in json.dumps(payload).lower()


def test_default_tessdata_lives_under_local_app_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(Path("local-root")))
    folders = default_tessdata()
    assert folders.fast == Path("local-root") / "DocSearchDev" / "tessdata_fast"
    assert folders.best == Path("local-root") / "DocSearchDev" / "tessdata_best"


def test_preprocessed_page_keeps_its_size_at_the_same_dpi(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    _make_text_pdf(source, [FICTION_TEXT])
    target = tmp_path / "pre.pdf"
    _write_preprocessed_pdf(source, 1, 200, target)
    with pymupdf.open(str(source)) as original, pymupdf.open(str(target)) as processed:
        before = original[0].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
        after = processed[0].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
    assert abs(after.width - before.width) <= 1
    assert abs(after.height - before.height) <= 1


def test_set_b_reads_one_case_per_page(tmp_path: Path) -> None:
    folder = tmp_path / "ocr_truth"
    _make_text_pdf(folder / "doc-one.pdf", [FICTION_TEXT, "Trang hai"])
    (folder / "doc-one.txt").write_text(f"{FICTION_TEXT}\f{'Trang hai'}\n", encoding="utf-8")
    cases = set_b_cases(folder)
    assert [case.page for case in cases] == [1, 2]
    assert {case.set_name for case in cases} == {"set_b"}
    assert cases[0].truth == FICTION_TEXT


def test_set_b_rejects_a_page_count_mismatch(tmp_path: Path) -> None:
    folder = tmp_path / "ocr_truth"
    _make_text_pdf(folder / "doc-one.pdf", [FICTION_TEXT])
    (folder / "doc-one.txt").write_text(f"{FICTION_TEXT}\f{FICTION_TEXT}", encoding="utf-8")
    with pytest.raises(BenchDataError) as error:
        set_b_cases(folder)
    assert "doc-one" not in str(error.value)


def test_real_data_folder_needs_the_environment_variable(tmp_path: Path) -> None:
    with pytest.raises(BenchDataError):
        real_data_folder({})
    with pytest.raises(BenchDataError):
        real_data_folder({"DOCSEARCH_REAL_DATA": str(tmp_path)})
    (tmp_path / "ocr_truth").mkdir()
    assert real_data_folder({"DOCSEARCH_REAL_DATA": str(tmp_path)}) == tmp_path / "ocr_truth"


def test_help_documents_the_set_b_layout(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    text = capsys.readouterr().out
    assert "ocr_truth" in text
    assert "form feed" in text


def test_script_file_runs_the_same_main() -> None:
    module = _load_script()
    assert module.main is main


def test_count_below_one_is_a_usage_error(tmp_path: Path) -> None:
    code = main(["--count", "0", "--out", str(tmp_path)], ocr_factory=_never_called)
    assert code == 2


def test_real_run_without_data_is_a_usage_error(tmp_path: Path) -> None:
    code = main(["--real", "--out", str(tmp_path)], ocr_factory=_never_called, env={})
    assert code == 2


def test_real_run_on_stand_in_writes_aggregates_only(tmp_path: Path) -> None:
    real_root = tmp_path / "real"
    folder = real_root / "ocr_truth"
    name = "synthetic-stand-in"
    _make_text_pdf(folder / f"{name}.pdf", [FICTION_TEXT])
    (folder / f"{name}.txt").write_text(FICTION_TEXT, encoding="utf-8")
    out = tmp_path / "out"
    cases = set_b_cases(folder)
    ocr = _fake_truth_ocr(cases, wrong=frozenset(build_grid()[:3]))

    code = main(
        ["--real", "--out", str(out), "--quick"],
        ocr_factory=lambda _tessdata, _scratch: ocr,
        env={"DOCSEARCH_REAL_DATA": str(real_root)},
    )
    assert code == 0
    markdown = (out / "ocr_benchmark_set_b.md").read_text(encoding="utf-8")
    payload = (out / "ocr_benchmark_set_b.json").read_text(encoding="utf-8")
    for text in (markdown, payload):
        assert name not in text
        assert FICTION_TEXT not in text
        assert str(folder) not in text
    assert "### set_b" in markdown


def test_set_a_quick_run_writes_both_files(tmp_path: Path) -> None:
    def truth_ocr(_tessdata: TessdataFolders, scratch: Path) -> OcrFn:
        del scratch

        def ocr(config: OcrConfig, pdf: Path, page: int) -> str:
            return read_truth(pdf).units[page - 1].text

        return ocr

    code = main(["--quick", "--out", str(tmp_path)], ocr_factory=truth_ocr)
    assert code == 0
    payload = json.loads((tmp_path / "ocr_benchmark_set_a.json").read_text(encoding="utf-8"))
    assert set(payload["profiles"]) == set(PROFILES)
    markdown = (tmp_path / "ocr_benchmark_set_a.md").read_text(encoding="utf-8")
    assert "Recommended:" in markdown
    assert (tmp_path / "ocr_benchmark_set_a.md").is_file()


def test_missing_tessdata_folders_are_reported(tmp_path: Path) -> None:
    folders = TessdataFolders(fast=tmp_path / "missing", best=tmp_path / "missing")
    with pytest.raises(OcrUnavailableError):
        folders.check()


def _never_called(_tessdata: TessdataFolders, _scratch: Path) -> OcrFn:
    raise AssertionError("the OCR factory must not be used on this path")
