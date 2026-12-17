"""Tests for the OCR preprocessing steps, the step registry and the pipeline.

All images are synthetic: text-like bars drawn with Pillow, or a page rendered from a made-up
sentence by PyMuPDF. The real-OSD test carries the ``ocr`` marker and skips when the Tesseract
program or its orientation data is missing.
"""

from __future__ import annotations

import io
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw

from docsearch.common.errors import DocSearchError
from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.ocr import builtin_steps, preprocess
from docsearch.ocr.base import OcrError, OcrUnavailableError, find_tesseract_exe
from docsearch.ocr.preprocess import (
    AutoRotateStep,
    DenoiseStep,
    DeskewStep,
    NormalizeStep,
    PreprocessError,
    PreprocessPipeline,
    StepRegistry,
    estimate_skew,
    parse_osd_rotation,
    tesseract_orientation,
)

WHITE = 255
TESSDATA_ENV = "TESSDATA_PREFIX"
OSD_DATA = "osd.traineddata"
BUILTIN_NAMES = ("deskew", "normalize", "denoise", "autorotate")


def _text_page(width: int = 800, height: int = 1000) -> Image.Image:
    """A straight page of text-like bars: a row of word blocks every 30 pixels."""
    page = Image.new("L", (width, height), WHITE)
    draw = ImageDraw.Draw(page)
    for top in range(80, height - 80, 30):
        left = 60
        while left < width - 120:
            word = 20 + (left * 7 + top * 3) % 40
            draw.rectangle((left, top, left + word, top + 12), fill=0)
            left += word + 14
    return page


def _tilt(page: Image.Image, degrees: float) -> Image.Image:
    """The page turned counter-clockwise by ``degrees``, corners filled white."""
    return page.rotate(degrees, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=WHITE)


def _pixels(image: Image.Image) -> np.ndarray:
    return np.asarray(image)


class _Recorder:
    """A fake step that records its name when it runs and leaves the image unchanged."""

    def __init__(self, name: str, log: list[str]) -> None:
        self.name = name
        self._log = log

    def apply(self, image: Image.Image) -> Image.Image:
        self._log.append(self.name)
        return image


class _NoApply:
    name = "broken"


# --- deskew -----------------------------------------------------------------------------------


def test_estimate_skew_measures_a_three_degree_tilt() -> None:
    straight = _text_page()
    tilted = _tilt(straight, 3.0)
    # A page turned counter-clockwise by 3 degrees needs a clockwise turn of 3 degrees.
    assert abs(estimate_skew(tilted) + 3.0) < 0.5


def test_deskew_recovers_a_three_degree_tilt() -> None:
    tilted = _tilt(_text_page(), 3.0)
    result = DeskewStep().apply(tilted)
    assert result.mode == "L"
    assert result.size == tilted.size
    assert abs(estimate_skew(result)) < 0.5


def test_deskew_does_not_modify_its_input() -> None:
    tilted = _tilt(_text_page(), 3.0)
    before = tilted.tobytes()
    DeskewStep().apply(tilted)
    assert tilted.tobytes() == before


def test_deskew_leaves_a_straight_page_unchanged() -> None:
    straight = _text_page()
    result = DeskewStep().apply(straight)
    assert np.array_equal(_pixels(result), _pixels(straight))


def test_deskew_handles_a_400_dpi_a3_page_quickly() -> None:
    tilted = _tilt(_text_page(3000, 4200), 3.0)
    started = time.perf_counter()
    result = DeskewStep().apply(tilted)
    elapsed = time.perf_counter() - started
    assert result.size == tilted.size
    assert elapsed < 3.0


# --- normalize and denoise --------------------------------------------------------------------


def test_normalize_stretches_low_contrast_to_full_range() -> None:
    ramp = np.tile(np.linspace(100, 140, 200, dtype=np.uint8), (100, 1))
    result = NormalizeStep().apply(Image.fromarray(ramp))
    arr = _pixels(result)
    assert arr.min() == 0
    assert arr.max() == WHITE


def test_normalize_keeps_a_flat_page_flat() -> None:
    flat = Image.new("L", (50, 50), 180)
    result = NormalizeStep().apply(flat)
    assert np.array_equal(_pixels(result), _pixels(flat))


def test_denoise_lowers_the_variance_of_a_noisy_flat_image() -> None:
    rng = np.random.default_rng(0)
    noisy = np.clip(128 + rng.normal(0.0, 20.0, (200, 200)), 0, WHITE).astype(np.uint8)
    result = DenoiseStep().apply(Image.fromarray(noisy))
    assert result.mode == "L"
    assert _pixels(result).var() < 0.5 * noisy.var()


# --- auto-rotate ------------------------------------------------------------------------------


def _block_top_left() -> Image.Image:
    """A portrait page, 100 wide and 200 high, with a dark block in its top-left corner."""
    arr = np.full((200, 100), WHITE, dtype=np.uint8)
    arr[:40, :30] = 0
    return Image.fromarray(arr)


def _dark_quadrant(image: Image.Image) -> tuple[str, str]:
    """(vertical, horizontal) quadrant holding the centre of the dark pixels."""
    rows, cols = np.nonzero(_pixels(image) < 128)
    height, width = image.size[1], image.size[0]
    vertical = "top" if rows.mean() < height / 2 else "bottom"
    horizontal = "left" if cols.mean() < width / 2 else "right"
    return vertical, horizontal


@pytest.mark.parametrize(
    ("degrees", "quadrant"),
    [(90, ("top", "right")), (180, ("bottom", "right")), (270, ("bottom", "left"))],
)
def test_autorotate_turns_the_page_clockwise_by_the_reported_angle(
    degrees: int, quadrant: tuple[str, str]
) -> None:
    page = _block_top_left()
    result = AutoRotateStep(orientation=lambda _image: degrees).apply(page)
    assert _dark_quadrant(result) == quadrant
    if degrees == 180:
        assert result.size == page.size
    else:
        assert result.size == (page.size[1], page.size[0])


def test_autorotate_with_zero_degrees_keeps_the_page() -> None:
    page = _block_top_left()
    result = AutoRotateStep(orientation=lambda _image: 0).apply(page)
    assert np.array_equal(_pixels(result), _pixels(page))


def test_autorotate_rejects_an_angle_that_is_not_a_quarter_turn() -> None:
    with pytest.raises(PreprocessError, match="must be 0, 90, 180 or 270"):
        AutoRotateStep(orientation=lambda _image: 45).apply(_block_top_left())


def test_autorotate_leaves_the_page_when_tesseract_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(explicit: object) -> None:
        raise OcrUnavailableError("Tesseract is not installed")

    monkeypatch.setattr(preprocess, "find_tesseract_exe", missing)
    page = _block_top_left()
    result = AutoRotateStep().apply(page)
    assert np.array_equal(_pixels(result), _pixels(page))


def test_parse_osd_rotation_reads_the_rotate_line() -> None:
    output = "Page number: 0\nOrientation in degrees: 90\nRotate: 270\nScript: Latin\n"
    assert parse_osd_rotation(output) == 270


def test_parse_osd_rotation_without_answer_is_zero() -> None:
    assert parse_osd_rotation("Warning: Too few characters. Skipping this page\n") == 0


def test_parse_osd_rotation_rejects_an_impossible_angle() -> None:
    with pytest.raises(OcrError, match="impossible angle"):
        parse_osd_rotation("Rotate: 45\n")


def _rendered_text_page() -> Image.Image:
    """A page with made-up English text, rendered to greyscale at 200 DPI by PyMuPDF."""
    document = pymupdf.open()
    try:
        page = document.new_page(width=595, height=842)
        body = "\n".join(
            f"Line {number}: the quick report lists invoice totals and delivery dates."
            for number in range(1, 40)
        )
        page.insert_textbox(pymupdf.Rect(40, 40, 555, 800), body, fontname="helv", fontsize=11)
        pixmap = page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
        rendered = Image.open(io.BytesIO(pixmap.tobytes("png")))
        return rendered.convert("L")
    finally:
        document.close()


def _osd_ready() -> bool:
    """True when the Tesseract program and its orientation data can be used."""
    try:
        find_tesseract_exe(None)
    except OcrUnavailableError:
        return False
    prefix = os.environ.get(TESSDATA_ENV, "").strip()
    return bool(prefix) and (Path(prefix) / OSD_DATA).is_file()


@pytest.mark.ocr
def test_real_osd_has_no_answer_for_a_blank_page() -> None:
    if not _osd_ready():
        pytest.skip("Tesseract program or osd.traineddata is not available")
    assert tesseract_orientation(Image.new("L", (1200, 1600), WHITE)) == 0


def _fake_osd_run(returncode: int, stderr: bytes) -> object:
    """A stand-in for ``subprocess.run`` that answers like a failed Tesseract run."""

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, returncode, b"", stderr)

    return run


def test_osd_with_too_few_characters_is_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preprocess, "find_tesseract_exe", lambda _explicit: Path("tesseract"))
    monkeypatch.setattr(
        preprocess.subprocess,
        "run",
        _fake_osd_run(1, b"Too few characters. Skipping this page\n"),
    )
    assert tesseract_orientation(_block_top_left()) == 0


def test_osd_failure_other_than_too_few_characters_is_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(preprocess, "find_tesseract_exe", lambda _explicit: Path("tesseract"))
    monkeypatch.setattr(preprocess.subprocess, "run", _fake_osd_run(1, b"Failed loading language"))
    with pytest.raises(OcrError, match="exited with code 1"):
        tesseract_orientation(_block_top_left())


@pytest.mark.ocr
def test_real_osd_turns_a_sideways_text_page_upright() -> None:
    if not _osd_ready():
        pytest.skip("Tesseract program or osd.traineddata is not available")
    upright = _rendered_text_page()
    sideways = upright.rotate(-90, expand=True)
    assert tesseract_orientation(upright) == 0
    assert tesseract_orientation(sideways) != 0
    fixed = AutoRotateStep().apply(sideways)
    assert fixed.size == upright.size
    assert tesseract_orientation(fixed) == 0


# --- registry and pipeline --------------------------------------------------------------------


def test_pipeline_runs_the_named_steps_in_the_given_order() -> None:
    log: list[str] = []
    registry = StepRegistry(
        [_Recorder("first", log), _Recorder("second", log), _Recorder("third", log)]
    )
    registry.pipeline(["third", "first"]).apply(Image.new("L", (4, 4), 0))
    assert log == ["third", "first"]


def test_empty_pipeline_returns_the_same_image() -> None:
    image = Image.new("L", (4, 4), 0)
    assert PreprocessPipeline([]).apply(image) is image


def test_unknown_step_name_is_a_typed_error_listing_the_valid_names() -> None:
    registry = StepRegistry(builtin_steps())
    valid = "valid names: deskew, normalize, denoise, autorotate"
    with pytest.raises(PreprocessError, match=valid):
        registry.pipeline(["deskew", "sharpen"])


def test_preprocess_error_is_a_docsearch_error() -> None:
    assert issubclass(PreprocessError, DocSearchError)


def test_duplicate_step_name_is_rejected() -> None:
    log: list[str] = []
    with pytest.raises(PreprocessError, match="registered twice"):
        StepRegistry([_Recorder("same", log), _Recorder("same", log)])


def test_step_without_apply_is_rejected() -> None:
    with pytest.raises(PreprocessError, match="no callable apply"):
        StepRegistry([_NoApply()])


def test_builtin_registry_has_the_four_named_steps() -> None:
    assert StepRegistry(builtin_steps()).names() == BUILTIN_NAMES


def test_builtin_pipeline_runs_on_a_page() -> None:
    page = _tilt(_text_page(400, 500), 2.0)
    pipeline = StepRegistry(builtin_steps()).pipeline(["deskew", "normalize", "denoise"])
    result = pipeline.apply(page)
    assert result.mode == "L"
    assert result.size == page.size


def test_osd_runs_without_a_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preprocess, "find_tesseract_exe", lambda _explicit: Path("tesseract"))
    flags: list[object] = []

    def recording(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        flags.append(kwargs.get("creationflags"))
        return subprocess.CompletedProcess(args, 0, b"Rotate: 0\n", b"")

    monkeypatch.setattr(preprocess.subprocess, "run", recording)
    assert tesseract_orientation(_block_top_left()) == 0
    assert flags == [NO_WINDOW]
