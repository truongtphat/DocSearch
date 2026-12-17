"""Tests for the direct Tesseract engine.

Contract tests run the shared suite (``contract.py``) with the 2% CER target (D-036). Tests that
run the real program carry the ``tesseract_ready`` fixture and skip when the program or the
language files are missing. The TSV parser tests and the fake-subprocess tests need no
Tesseract and always run.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.ocr import tesseract_engine
from docsearch.ocr.base import (
    OcrError,
    OcrSettings,
    OcrUnavailableError,
    find_tesseract_exe,
)
from docsearch.ocr.tesseract_engine import (
    OCR_TIMEOUT_SECONDS,
    PDF_SETTING,
    TESSDATA_ENV,
    TSV_SETTING,
    TesseractEngine,
    parse_tsv,
    tessdata_folder,
)
from docsearch_testkit.pdf_gen import generate_set_a
from tests.ocr import contract

pytestmark = pytest.mark.ocr

CER_TARGET = 0.02
REQUIRED_LANGUAGE_FILES = ("vie.traineddata", "eng.traineddata")
TSV_HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)


def _word(block: int, par: int, line: int, text: str, conf: str) -> str:
    """One word row of Tesseract's TSV output."""
    return f"5\t1\t{block}\t{par}\t{line}\t1\t0\t0\t10\t10\t{conf}\t{text}"


def _structure(level: int, block: int) -> str:
    """A page, block or line row: no text, confidence -1."""
    return f"{level}\t1\t{block}\t0\t0\t0\t0\t0\t800\t600\t-1\t"


def _tsv(*rows: str) -> str:
    return "\n".join((TSV_HEADER, *rows)) + "\n"


@pytest.fixture
def tesseract_ready() -> Iterator[None]:
    """Skip the test when the Tesseract program or its language data is not available."""
    try:
        find_tesseract_exe(None)
    except OcrUnavailableError:
        pytest.skip("the Tesseract program is not installed")
    try:
        folder = tessdata_folder(OcrSettings())
    except OcrUnavailableError:
        pytest.skip(f"{TESSDATA_ENV} is not set")
    missing = [name for name in REQUIRED_LANGUAGE_FILES if not (folder / name).is_file()]
    if missing:
        pytest.skip(f"Tesseract language files missing: {', '.join(missing)}")
    yield


# Shared contract suite, 2% target.


def test_contract_reads_scanned_page(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_reads_scanned_page(TesseractEngine(), tmp_path, CER_TARGET)


def test_contract_confidence_is_none_or_percent(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_confidence_is_none_or_percent(TesseractEngine(), tmp_path)


def test_contract_clean_profile_cer_below_two_percent(
    tmp_path: Path, tesseract_ready: None
) -> None:
    contract.check_clean_profile_cer(TesseractEngine(), tmp_path, CER_TARGET)


def test_contract_vietnamese_accents_survive(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_accents_survive(TesseractEngine(), tmp_path)


def test_contract_out_of_range_page_raises_ocr_error(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_out_of_range_page(TesseractEngine(), tmp_path)


def test_contract_missing_tessdata_raises_unavailable(tmp_path: Path) -> None:
    contract.check_missing_tessdata(TesseractEngine(), tmp_path)


def test_contract_source_pdf_is_unchanged(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_source_unchanged(TesseractEngine(), tmp_path)


def test_contract_pdf_page_bytes_are_searchable(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_pdf_page_searchable(TesseractEngine(), tmp_path)


# Real run: confidence is measured.


def test_real_run_gives_mean_confidence_between_0_and_100(
    tmp_path: Path, tesseract_ready: None
) -> None:
    sample = contract.scan_set(tmp_path, 1)[0]
    result = TesseractEngine().ocr_page(sample.pdf, 1, OcrSettings())
    assert result.mean_confidence is not None, "Tesseract must report a confidence"
    assert 0 < result.mean_confidence <= 100, f"confidence {result.mean_confidence}"


# TSV parser.


def test_parse_mean_confidence_is_the_mean_of_word_confidences() -> None:
    tsv = _tsv(_word(1, 1, 1, "Xin", "90"), _word(1, 1, 1, "chào", "70"))
    text, confidence = parse_tsv(tsv)
    assert text == "Xin chào"
    assert confidence == pytest.approx(80.0)


def test_parse_ignores_structure_rows_for_confidence() -> None:
    tsv = _tsv(
        _structure(1, 0),
        _structure(2, 1),
        _structure(4, 1),
        _word(1, 1, 1, "abc", "60"),
    )
    text, confidence = parse_tsv(tsv)
    assert text == "abc"
    assert confidence == pytest.approx(60.0)


def test_parse_empty_page_gives_empty_text_and_no_confidence() -> None:
    assert parse_tsv(_tsv(_structure(1, 0))) == ("", None)
    assert parse_tsv(TSV_HEADER + "\n") == ("", None)


def test_parse_word_without_measured_confidence_has_no_mean() -> None:
    text, confidence = parse_tsv(_tsv(_word(1, 1, 1, "abc", "-1")))
    assert text == "abc"
    assert confidence is None


def test_parse_keeps_quotes_inside_words() -> None:
    text, _ = parse_tsv(_tsv(_word(1, 1, 1, '"quoted"', "80"), _word(1, 1, 1, "it's", "80")))
    assert text == '"quoted" it\'s'


def test_parse_keeps_vietnamese_words() -> None:
    text, _ = parse_tsv(_tsv(_word(1, 1, 1, "Nguyễn", "95"), _word(1, 1, 1, "Đạt", "95")))
    assert text == "Nguyễn Đạt"


def test_parse_lays_out_lines_and_paragraphs() -> None:
    tsv = _tsv(
        _word(1, 1, 1, "one", "90"),
        _word(1, 1, 1, "two", "90"),
        _word(1, 1, 2, "three", "90"),
        _word(1, 2, 3, "four", "90"),
        _word(2, 1, 1, "five", "90"),
    )
    text, _ = parse_tsv(tsv)
    assert text == "one two\nthree\n\nfour\n\nfive"


def test_parse_accepts_windows_line_endings() -> None:
    tsv = _tsv(_word(1, 1, 1, "abc", "50"), _word(1, 1, 2, "def", "70")).replace("\n", "\r\n")
    text, confidence = parse_tsv(tsv)
    assert text == "abc\ndef"
    assert confidence == pytest.approx(60.0)


def test_parse_rejects_a_malformed_row() -> None:
    with pytest.raises(OcrError, match="unexpected row"):
        parse_tsv(_tsv("5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90"))


def test_parse_rejects_a_bad_confidence() -> None:
    with pytest.raises(OcrError, match="confidence"):
        parse_tsv(_tsv(_word(1, 1, 1, "abc", "high")))


# Fake program: command line, timeout, exit codes, second pass, availability.

FAKE_TSV = _tsv(_word(1, 1, 1, "Xin", "88"), _word(1, 1, 1, "chào", "72")).encode("utf-8")


class FakeRun:
    """Stands in for ``subprocess.run``; records each command line and writes a PDF on request."""

    def __init__(
        self,
        stdout: bytes = FAKE_TSV,
        returncode: int = 0,
        stderr: bytes = b"",
        error: BaseException | None = None,
    ) -> None:
        self.stdout = stdout
        self.returncode = returncode
        self.stderr = stderr
        self.error = error
        self.calls: list[list[str]] = []
        self.timeouts: list[object] = []

    def __call__(self, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(args))
        self.timeouts.append(kwargs.get("timeout"))
        if self.error is not None:
            raise self.error
        if args[-1] == PDF_SETTING:
            Path(args[2] + ".pdf").write_bytes(b"%PDF-fake")
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, self.stderr)


@pytest.fixture
def fake_install(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A fake program file, a language folder with the two data files, and a PDF."""
    exe = tmp_path / "tesseract.exe"
    exe.write_bytes(b"not a real program")
    tessdata = tmp_path / "tessdata"
    tessdata.mkdir()
    for name in REQUIRED_LANGUAGE_FILES:
        (tessdata / name).write_bytes(b"")
    pdf = generate_set_a(tmp_path / "source", count=1)[0]
    return exe, tessdata, pdf


def _settings(exe: Path, tessdata: Path, **extra: Any) -> OcrSettings:
    return OcrSettings(tesseract_exe=exe, tessdata_dir=tessdata, **extra)


def _patch_run(monkeypatch: pytest.MonkeyPatch, fake: FakeRun) -> None:
    monkeypatch.setattr(tesseract_engine.subprocess, "run", fake)


def test_psm_is_passed_on_the_command_line(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata, psm=6))
    args = fake.calls[0]
    assert args[args.index("--psm") + 1] == "6"
    assert args[args.index("-l") + 1] == "vie+eng"
    assert args[args.index("--tessdata-dir") + 1] == str(tessdata)
    assert args[args.index("stdout") + 1] == "-l"
    assert args[-1] == TSV_SETTING


def test_default_psm_is_tesseracts_default_three(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))
    assert fake.calls[0][fake.calls[0].index("--psm") + 1] == "3"


def test_run_has_the_fixed_timeout(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))
    assert fake.timeouts == [OCR_TIMEOUT_SECONDS]


def test_fake_run_gives_text_and_confidence(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    _patch_run(monkeypatch, FakeRun())
    result = TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))
    assert result.text == "Xin chào"
    assert result.mean_confidence == pytest.approx(80.0)
    assert result.pdf_page_bytes is None


def test_want_pdf_page_runs_a_second_pass(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    result = TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata, want_pdf_page=True))
    assert result.pdf_page_bytes == b"%PDF-fake"
    assert len(fake.calls) == 2
    assert fake.calls[1][-1] == PDF_SETTING


def test_timeout_maps_to_ocr_error(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    timeout = subprocess.TimeoutExpired(cmd="tesseract", timeout=OCR_TIMEOUT_SECONDS)
    _patch_run(monkeypatch, FakeRun(error=timeout))
    with pytest.raises(OcrError, match="timed out on page 1"):
        TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))


def test_nonzero_exit_reports_code_and_only_a_short_stderr(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    _patch_run(monkeypatch, FakeRun(returncode=2, stderr=b"x" * 500))
    with pytest.raises(OcrError, match="code 2") as info:
        TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))
    assert "x" * 201 not in str(info.value)


def test_missing_pdf_output_raises_ocr_error(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install

    def run_without_output(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        stdout = FAKE_TSV if args[-1] == TSV_SETTING else b""
        return subprocess.CompletedProcess(args, 0, stdout, b"")

    monkeypatch.setattr(tesseract_engine.subprocess, "run", run_without_output)
    with pytest.raises(OcrError, match="wrote no PDF"):
        TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata, want_pdf_page=True))


def test_missing_program_is_unavailable(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _, tessdata, pdf = fake_install
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    settings = _settings(tmp_path / "absent.exe", tessdata)
    with pytest.raises(OcrUnavailableError):
        TesseractEngine().ocr_page(pdf, 1, settings)
    assert fake.calls == []


def test_missing_language_data_is_unavailable_before_any_run(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exe, _, pdf = fake_install
    empty = tmp_path / "empty_tessdata"
    empty.mkdir()
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    with pytest.raises(OcrUnavailableError, match="vie"):
        TesseractEngine().ocr_page(pdf, 1, _settings(exe, empty))
    assert fake.calls == []


def test_no_tessdata_setting_and_no_environment_is_unavailable(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, _, pdf = fake_install
    monkeypatch.delenv(TESSDATA_ENV, raising=False)
    with pytest.raises(OcrUnavailableError, match="not set"):
        TesseractEngine().ocr_page(pdf, 1, OcrSettings(tesseract_exe=exe))


def test_tessdata_comes_from_the_environment_when_not_set(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    monkeypatch.setenv(TESSDATA_ENV, str(tessdata))
    fake = FakeRun()
    _patch_run(monkeypatch, fake)
    TesseractEngine().ocr_page(pdf, 1, OcrSettings(tesseract_exe=exe))
    assert fake.calls[0][fake.calls[0].index("--tessdata-dir") + 1] == str(tessdata)


def test_source_pdf_is_not_written_by_a_fake_run(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    before = pdf.read_bytes()
    _patch_run(monkeypatch, FakeRun())
    TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata, want_pdf_page=True))
    assert pdf.read_bytes() == before


def test_run_starts_tesseract_without_a_window(
    fake_install: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    exe, tessdata, pdf = fake_install
    fake = FakeRun()
    flags: list[object] = []

    def recording(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        flags.append(kwargs.get("creationflags"))
        return fake(args, **kwargs)

    monkeypatch.setattr(tesseract_engine.subprocess, "run", recording)
    TesseractEngine().ocr_page(pdf, 1, _settings(exe, tessdata))
    assert fake.calls
    assert flags == [NO_WINDOW] * len(fake.calls)
