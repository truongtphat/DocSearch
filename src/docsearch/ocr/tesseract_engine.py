# PyMuPDF renders the page; its stubs are untyped, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Direct Tesseract OCR engine: runs ``tesseract.exe`` on one rendered page.

The page is rendered to a PNG in a temporary folder that is deleted afterwards. The TSV output
gives the text and the mean word confidence, which the PyMuPDF engine cannot give. A searchable
PDF of the page is a second Tesseract run that writes ``out.pdf`` into the same folder.
"""

from __future__ import annotations

import csv
import io
import os
import subprocess
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.domain.preview import WordBox
from docsearch.ocr.base import (
    TESSDATA_ENV,
    OcrError,
    OcrResult,
    OcrSettings,
    OcrUnavailableError,
    check_language_data,
    find_tesseract_exe,
)
from docsearch.ocr.pdf_pages import open_read_only, select_page

DEFAULT_PSM = 3
OCR_TIMEOUT_SECONDS = 120
STDERR_LIMIT = 200
TSV_COLUMNS = 12
TSV_HEADER_FIRST_CELL = "level"
WORD_LEVEL = "5"
MISSING_CONFIDENCE = -1.0
POINTS_PER_INCH = 72
PAGE_IMAGE_NAME = "page.png"
PDF_OUTPUT_BASE = "out"
# The output settings are given with -c, not as the "tsv" / "pdf" config names: those names are
# read from <tessdata>/configs, which the fast language folder (tessdata_fast) does not have, so
# Tesseract silently fell back to plain text. -c needs no config folder.
TSV_SETTING = "tessedit_create_tsv=1"
PDF_SETTING = "tessedit_create_pdf=1"


@dataclass(frozen=True)
class _Word:
    """One recognised word of the TSV output."""

    block: str
    paragraph: str
    line: str
    text: str
    conf: float


class TesseractEngine:
    """OCR by running the Tesseract program on a PNG of the page."""

    name: str = "tesseract"

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        """Word rectangles of page ``page_no`` in points, from one Tesseract TSV run (M5-T04).

        Same error contract as :meth:`ocr_page`. The PDF is only read.
        """
        exe = find_tesseract_exe(settings.tesseract_exe)
        tessdata = tessdata_folder(settings)
        check_language_data(tessdata, settings.languages)
        document = open_read_only(pdf)
        try:
            page = select_page(document, page_no, pdf)
            return _boxes_with_tesseract(exe, page, page_no, tessdata, settings)
        finally:
            document.close()

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        """OCR page ``page_no`` (1-based) of ``pdf``. The PDF is only read.

        Raises ``OcrUnavailableError`` when the program or a language file is missing and
        ``OcrError`` for any other failure (unreadable PDF, page out of range, timeout,
        non-zero exit of Tesseract, malformed output).
        """
        exe = find_tesseract_exe(settings.tesseract_exe)
        tessdata = tessdata_folder(settings)
        check_language_data(tessdata, settings.languages)
        document = open_read_only(pdf)
        try:
            page = select_page(document, page_no, pdf)
            return _ocr_with_tesseract(exe, page, page_no, tessdata, settings)
        finally:
            document.close()


def tessdata_folder(settings: OcrSettings) -> Path:
    """The folder with the language files: the setting, else the TESSDATA_PREFIX variable."""
    if settings.tessdata_dir is not None:
        return settings.tessdata_dir
    prefix = os.environ.get(TESSDATA_ENV, "").strip()
    if not prefix:
        raise OcrUnavailableError("the Tesseract language data folder is not set")
    return Path(prefix)


def parse_tsv(tsv: str) -> tuple[str, float | None]:
    """Text and mean word confidence (0-100) of Tesseract's TSV output.

    Words of a line are joined with spaces, lines with newlines, and paragraphs (and blocks)
    are separated by a blank line. Only word rows (level 5) with text count. Rows with
    confidence -1 are not measured and are left out of the mean. The mean is ``None`` when
    no word has a measured confidence (an empty page gives ``("", None)``).
    """
    words = list(_word_rows(tsv))
    return _join_text(words), _mean_confidence(words)


def _word_cells(tsv: str) -> Iterator[list[str]]:
    """The cells of each word row (level 5, with text) of the TSV output. Checks the row shape."""
    reader = csv.reader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    for row in reader:
        if not row or row[0] == TSV_HEADER_FIRST_CELL:
            continue
        if len(row) != TSV_COLUMNS:
            raise OcrError("unexpected row in Tesseract output")
        if row[0] != WORD_LEVEL or not row[11].strip():
            continue
        yield row


def _confidence_cell(row: list[str]) -> float:
    """The confidence of a word row (column 11) as written; -1 when Tesseract did not measure it."""
    try:
        return float(row[10])
    except ValueError as exc:
        raise OcrError("unexpected confidence in Tesseract output") from exc


def _word_rows(tsv: str) -> Iterator[_Word]:
    for row in _word_cells(tsv):
        conf = _confidence_cell(row)
        yield _Word(block=row[2], paragraph=row[3], line=row[4], text=row[11], conf=conf)


def word_boxes(tsv: str, dpi: int) -> tuple[WordBox, ...]:
    """Word rectangles of Tesseract's TSV output in points (M5-T04), with their confidence.

    Tesseract gives pixels of the image it read, rendered at ``dpi``; a point is 1/72 inch, so
    each pixel is ``72 / dpi`` points. The page's own space starts at the top left, as Tesseract's.
    A confidence of -1 (not measured) becomes ``None`` (M15-T12).
    """
    scale = POINTS_PER_INCH / dpi
    boxes: list[WordBox] = []
    for row in _word_cells(tsv):
        try:
            left, top, width, height = (float(value) for value in row[6:10])
        except ValueError as exc:
            raise OcrError("unexpected word box in Tesseract output") from exc
        boxes.append(
            WordBox(
                text=row[11],
                x0=left * scale,
                y0=top * scale,
                x1=(left + width) * scale,
                y1=(top + height) * scale,
                confidence=_measured(_confidence_cell(row)),
            )
        )
    return tuple(boxes)


def _measured(conf: float) -> float | None:
    """The confidence, or ``None`` when Tesseract did not measure it (the -1 of its output)."""
    return conf if conf > MISSING_CONFIDENCE else None


def _join_text(words: Sequence[_Word]) -> str:
    paragraphs: dict[tuple[str, str], dict[str, list[str]]] = {}
    for word in words:
        lines = paragraphs.setdefault((word.block, word.paragraph), {})
        lines.setdefault(word.line, []).append(word.text)
    return "\n\n".join(
        "\n".join(" ".join(texts) for texts in lines.values()) for lines in paragraphs.values()
    )


def _mean_confidence(words: Sequence[_Word]) -> float | None:
    measured = [word.conf for word in words if word.conf > MISSING_CONFIDENCE]
    if not measured:
        return None
    return sum(measured) / len(measured)


@dataclass(frozen=True)
class _TesseractJob:
    """Everything one Tesseract run on one page needs besides its output."""

    exe: Path
    image: Path
    languages: str
    tessdata: Path
    psm: int
    page_no: int

    def args(self, output: str, setting: str) -> list[str]:
        """The command line: program, image, output base, options, then one output setting."""
        return [
            str(self.exe),
            str(self.image),
            output,
            "-l",
            self.languages,
            "--tessdata-dir",
            str(self.tessdata),
            "--psm",
            str(self.psm),
            "-c",
            setting,
        ]


def _ocr_with_tesseract(
    exe: Path, page: pymupdf.Page, page_no: int, tessdata: Path, settings: OcrSettings
) -> OcrResult:
    psm = DEFAULT_PSM if settings.psm is None else settings.psm
    with tempfile.TemporaryDirectory() as workdir:
        image = Path(workdir) / PAGE_IMAGE_NAME
        _render_png(page, page_no, settings.dpi, image)
        job = _TesseractJob(exe, image, settings.languages, tessdata, psm, page_no)
        tsv_bytes = _run(job.args(output="stdout", setting=TSV_SETTING), page_no)
        text, confidence = parse_tsv(_decode(tsv_bytes, page_no))
        pdf_bytes: bytes | None = None
        if settings.want_pdf_page:
            pdf_bytes = _searchable_pdf(job, Path(workdir))
    return OcrResult(text=text, mean_confidence=confidence, pdf_page_bytes=pdf_bytes)


def _boxes_with_tesseract(
    exe: Path, page: pymupdf.Page, page_no: int, tessdata: Path, settings: OcrSettings
) -> tuple[WordBox, ...]:
    psm = DEFAULT_PSM if settings.psm is None else settings.psm
    with tempfile.TemporaryDirectory() as workdir:
        image = Path(workdir) / PAGE_IMAGE_NAME
        _render_png(page, page_no, settings.dpi, image)
        job = _TesseractJob(exe, image, settings.languages, tessdata, psm, page_no)
        tsv_bytes = _run(job.args(output="stdout", setting=TSV_SETTING), page_no)
    return word_boxes(_decode(tsv_bytes, page_no), settings.dpi)


def _searchable_pdf(job: _TesseractJob, workdir: Path) -> bytes:
    """Second Tesseract run: a one-page PDF written to ``<workdir>/out.pdf`` and read back."""
    base = workdir / PDF_OUTPUT_BASE
    _run(job.args(output=str(base), setting=PDF_SETTING), job.page_no)
    try:
        return (workdir / f"{PDF_OUTPUT_BASE}.pdf").read_bytes()
    except OSError as exc:
        raise OcrError(f"Tesseract wrote no PDF for page {job.page_no}") from exc


def _render_png(page: pymupdf.Page, page_no: int, dpi: int, target: Path) -> None:
    try:
        target.write_bytes(page.get_pixmap(dpi=dpi).tobytes("png"))
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError(f"cannot render page {page_no} for OCR") from exc


def _run(args: list[str], page_no: int) -> bytes:
    """Run Tesseract with ``args`` and return its standard output.

    The error text never contains page text: only the exit code and the first characters of
    the program's own error output are reported.
    """
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            timeout=OCR_TIMEOUT_SECONDS,
            check=False,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrError(f"OCR timed out on page {page_no}") from exc
    except OSError as exc:
        raise OcrError(f"cannot start Tesseract for page {page_no}") from exc
    if completed.returncode != 0:
        stderr = completed.stderr[:STDERR_LIMIT].decode("utf-8", errors="replace")
        raise OcrError(
            f"Tesseract exited with code {completed.returncode} on page {page_no}: {stderr}"
        )
    return completed.stdout


def _decode(data: bytes, page_no: int) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise OcrError(f"Tesseract output of page {page_no} is not UTF-8") from exc
