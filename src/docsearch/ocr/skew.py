"""Skew estimation for OCR deskew: the angle that makes the text lines level.

Split out of ``preprocess.py`` (M13-T25) to keep that module small. The search runs on a
downsampled, binarised copy of the page; the step classes stay in ``preprocess.py``.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from PIL import Image

GREY = "L"
WHITE = 255
ANALYSIS_LONG_SIDE = 1000
SKEW_RANGE_DEGREES = 5.0
COARSE_STEP_DEGREES = 1.0
FINE_STEP_DEGREES = 0.1
SCORE_CROP_MARGIN = 0.1


def _grey(image: Image.Image) -> Image.Image:
    """The image as greyscale; the same object when it already is greyscale."""
    return image if image.mode == GREY else image.convert(GREY)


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
