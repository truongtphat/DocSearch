"""Image preprocessing for OCR: steps, pipeline and registry. Works on Pillow images.

Preprocessing runs on the page image before OCR, so it has no PyMuPDF dependency: the engines
render the page and hand the image over. Every step takes an image and returns a new greyscale
image; the input image and the source file are never modified. Steps are plugins: they follow
``PreprocessStep`` and are registered by name in a ``StepRegistry``, so a pipeline is built from
the list of names in the settings. Adding a step means adding a class and listing it in
``builtin_steps()``; no other code changes.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
from PIL import Image, ImageFilter

from docsearch.common.errors import DocSearchError
from docsearch.ocr.base import (
    OcrError,
    OcrUnavailableError,
    find_tesseract_exe,
    osd_tessdata_args,
)

GREY = "L"
WHITE = 255
ANALYSIS_LONG_SIDE = 1000
SKEW_RANGE_DEGREES = 5.0
COARSE_STEP_DEGREES = 1.0
FINE_STEP_DEGREES = 0.1
SKIP_BELOW_DEGREES = 0.2
SCORE_CROP_MARGIN = 0.1
PERCENTILE_LOW = 1.0
PERCENTILE_HIGH = 99.0
MEDIAN_SIZE = 3
VALID_ROTATIONS = (0, 90, 180, 270)
OSD_TIMEOUT_SECONDS = 60
OSD_IMAGE_NAME = "page.png"
# Without a resolution Tesseract assumes 70 DPI and its orientation check is unreliable.
OSD_DPI = 300
TOO_FEW_CHARACTERS = b"Too few characters"
ROTATE_LINE = re.compile(r"^Rotate:\s*(\d+)\s*$", re.MULTILINE)

OrientationFn = Callable[[Image.Image], int]


class PreprocessError(DocSearchError):
    """A preprocessing step is invalid, unknown, or gave an impossible result."""


class PreprocessStep(Protocol):
    """One image preprocessing plugin.

    Attributes:
        name: Registry key of the step, unique and non-empty.
    """

    name: str

    def apply(self, image: Image.Image) -> Image.Image:
        """Return a new greyscale image. ``image`` is not modified."""
        ...


def _check_step(step: PreprocessStep) -> None:
    """Raise ``PreprocessError`` when a step does not satisfy the protocol."""
    name = getattr(step, "name", None)
    if not isinstance(name, str) or not name.strip():
        raise PreprocessError("preprocess step name must be a non-empty string")
    if not callable(getattr(step, "apply", None)):
        raise PreprocessError("preprocess step has no callable apply")


def _grey(image: Image.Image) -> Image.Image:
    """The image as greyscale; the same object when it already is greyscale."""
    return image if image.mode == GREY else image.convert(GREY)


def _to_grey(arr: np.ndarray) -> Image.Image:
    """Clip a float array to 0-255 and return it as a greyscale image."""
    clipped = np.clip(np.rint(arr), 0, WHITE).astype(np.uint8)
    return Image.fromarray(clipped)


class PreprocessPipeline:
    """Steps applied in the given order, one page at a time. No steps: the image unchanged."""

    def __init__(self, steps: Sequence[PreprocessStep]) -> None:
        self._steps: tuple[PreprocessStep, ...] = tuple(steps)

    def apply(self, image: Image.Image) -> Image.Image:
        """Run every step on ``image`` in order and return the result."""
        current = image
        for step in self._steps:
            current = step.apply(current)
        return current


class StepRegistry:
    """Preprocessing steps by name. Names are unique."""

    def __init__(self, steps: Iterable[PreprocessStep] = ()) -> None:
        self._by_name: dict[str, PreprocessStep] = {}
        for step in steps:
            self.register(step)

    def register(self, step: PreprocessStep) -> None:
        """Add a step. Raises ``PreprocessError`` if it is invalid or its name is taken."""
        _check_step(step)
        if step.name in self._by_name:
            raise PreprocessError(f"preprocess step {step.name!r} is registered twice")
        self._by_name[step.name] = step

    def names(self) -> tuple[str, ...]:
        """Registered step names in registration order."""
        return tuple(self._by_name)

    def get(self, name: str) -> PreprocessStep:
        """Return the step with this name. Raises ``PreprocessError`` listing the valid names."""
        try:
            return self._by_name[name]
        except KeyError:
            valid = ", ".join(self._by_name) or "none"
            raise PreprocessError(
                f"unknown preprocess step {name!r}; valid names: {valid}"
            ) from None

    def pipeline(self, names: Sequence[str]) -> PreprocessPipeline:
        """A pipeline of the named steps, in the order given. Unknown names raise."""
        return PreprocessPipeline([self.get(name) for name in names])


# --- deskew -----------------------------------------------------------------------------------


def estimate_skew(image: Image.Image) -> float:
    """Angle in degrees to pass to ``Image.rotate`` that makes the text lines level.

    The search runs on a downsampled, binarised copy: a coarse grid of 1 degree steps over
    -5..+5 degrees, then a 0.1 degree grid around the best coarse angle. The score of an angle
    is the variance of the row profile (ink per row) of the rotated image; level text lines give
    sharp peaks and so a large variance.
    """
    binary = _binarize(_analysis_image(_grey(image)))
    coarse = _best_angle(binary, _grid(0.0, SKEW_RANGE_DEGREES, COARSE_STEP_DEGREES))
    return _best_angle(binary, _grid(coarse, COARSE_STEP_DEGREES, FINE_STEP_DEGREES))


def _grid(centre: float, half_range: float, step: float) -> list[float]:
    """Angles from ``centre - half_range`` to ``centre + half_range`` in ``step`` increments."""
    count = round(half_range / step)
    return [round(centre + index * step, 4) for index in range(-count, count + 1)]


def _analysis_image(grey: Image.Image) -> Image.Image:
    """``grey`` shrunk so that its longest side is at most ``ANALYSIS_LONG_SIDE`` pixels."""
    scale = min(1.0, ANALYSIS_LONG_SIDE / max(grey.size))
    if scale >= 1.0:
        return grey
    width, height = grey.size
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return grey.resize(size, Image.Resampling.BOX)


def _binarize(grey: Image.Image) -> Image.Image:
    """Ink as 255 and paper as 0, split halfway between the darkest and lightest pixel."""
    arr = np.asarray(grey, dtype=np.uint8)
    threshold = (int(arr.min()) + int(arr.max())) / 2
    return Image.fromarray(np.where(arr < threshold, WHITE, 0).astype(np.uint8))


def _best_angle(binary: Image.Image, candidates: Sequence[float]) -> float:
    return max(candidates, key=lambda angle: _row_variance(binary, angle))


def _row_variance(binary: Image.Image, angle: float) -> float:
    """Variance of the ink per row of the central part of ``binary`` rotated by ``angle``.

    Only the central part is scored: for the small angles searched, its content is always
    inside the rotated image, so no angle is favoured by lost corners.
    """
    rotated = binary.rotate(angle, resample=Image.Resampling.BILINEAR, expand=False, fillcolor=0)
    width, height = rotated.size
    margin_x = int(width * SCORE_CROP_MARGIN)
    margin_y = int(height * SCORE_CROP_MARGIN)
    window = rotated.crop((margin_x, margin_y, width - margin_x, height - margin_y))
    profile = np.asarray(window, dtype=np.float64).sum(axis=1)
    return float(profile.var())


class DeskewStep:
    """Rotates the page so that its text lines are level. Pages within 0.2 degrees are kept."""

    name: str = "deskew"

    def apply(self, image: Image.Image) -> Image.Image:
        """The page rotated by the estimated skew, with white fill; the page itself if level."""
        grey = _grey(image)
        angle = estimate_skew(grey)
        if abs(angle) < SKIP_BELOW_DEGREES:
            return grey
        return grey.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=WHITE)


# --- normalize and denoise --------------------------------------------------------------------


class NormalizeStep:
    """Stretches the 1st-99th percentile of the grey levels over the full 0-255 range."""

    name: str = "normalize"

    def apply(self, image: Image.Image) -> Image.Image:
        """The page with its contrast stretched; a flat page is returned as it is."""
        grey = _grey(image)
        arr = np.asarray(grey, dtype=np.float64)
        low, high = np.percentile(arr, [PERCENTILE_LOW, PERCENTILE_HIGH])
        if high <= low:
            return grey
        return _to_grey((arr - low) * (WHITE / (high - low)))


class DenoiseStep:
    """Removes isolated speckle with a 3x3 median filter."""

    name: str = "denoise"

    def apply(self, image: Image.Image) -> Image.Image:
        """The page after the median filter."""
        return _grey(image).filter(ImageFilter.MedianFilter(MEDIAN_SIZE))


# --- auto-rotate ------------------------------------------------------------------------------


def parse_osd_rotation(output: str) -> int:
    """The ``Rotate:`` value of Tesseract's OSD output; 0 when OSD gave no answer.

    OSD gives no ``Rotate`` line for a page with too little text to decide on; such a page is
    left as it is. A value that is not a quarter turn is an ``OcrError``.
    """
    match = ROTATE_LINE.search(output)
    if match is None:
        return 0
    degrees = int(match.group(1))
    if degrees not in VALID_ROTATIONS:
        raise OcrError(f"Tesseract orientation check gave an impossible angle: {degrees}")
    return degrees


def _run_osd(exe: Path, page: Path) -> str:
    """Run Tesseract's orientation and script detection (``--psm 0``) and return its output.

    Tesseract exits with an error when a page has too few characters to decide on; that is
    reported as empty output (no answer). Any other failure raises ``OcrError``. The error
    text never contains page text.
    """
    try:
        completed = subprocess.run(
            [str(exe), str(page), "stdout", *osd_tessdata_args(), "--psm", "0"],
            capture_output=True,
            timeout=OSD_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrError("Tesseract orientation check timed out") from exc
    except OSError as exc:
        raise OcrError("cannot start Tesseract for the orientation check") from exc
    if completed.returncode != 0:
        if TOO_FEW_CHARACTERS in completed.stderr:
            return ""
        raise OcrError(f"Tesseract orientation check exited with code {completed.returncode}")
    return completed.stdout.decode("utf-8", errors="replace")


def tesseract_orientation(image: Image.Image) -> int:
    """Degrees to turn the page clockwise to make it upright, from Tesseract's OSD.

    Returns 0 when the Tesseract program is not installed, or when OSD has no answer (a page
    with too little text), so the step leaves the page as it is. Raises ``OcrError`` when the
    program runs but fails.
    """
    try:
        exe = find_tesseract_exe(None)
    except OcrUnavailableError:
        return 0
    with tempfile.TemporaryDirectory() as workdir:
        page = Path(workdir) / OSD_IMAGE_NAME
        image.save(page, format="PNG", dpi=(OSD_DPI, OSD_DPI))
        output = _run_osd(exe, page)
    return parse_osd_rotation(output)


class AutoRotateStep:
    """Turns the page upright by the angle an orientation function reports."""

    name: str = "autorotate"

    def __init__(self, orientation: OrientationFn | None = None) -> None:
        """``orientation`` gives the clockwise degrees (0, 90, 180 or 270) to turn the page.

        The default asks Tesseract's OSD; tests pass a fake.
        """
        self._orientation: OrientationFn = (
            tesseract_orientation if orientation is None else orientation
        )

    def apply(self, image: Image.Image) -> Image.Image:
        """The page turned clockwise by the reported degrees; unchanged for 0."""
        grey = _grey(image)
        degrees = self._orientation(grey)
        if degrees not in VALID_ROTATIONS:
            raise PreprocessError(f"orientation must be 0, 90, 180 or 270, not {degrees}")
        if degrees == 0:
            return grey
        # PIL rotates counter-clockwise, so a clockwise turn is the complementary angle.
        return grey.rotate((360 - degrees) % 360, expand=True, fillcolor=WHITE)
