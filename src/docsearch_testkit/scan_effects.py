"""Damage effects that make a clean page look like a poor scan.

Every effect is a pure function ``(img, rng, **params) -> Image`` working on greyscale
(mode "L") images. The random generator is passed in, so the same seed always gives the
same damage. Effects are chained by :func:`apply_effects` from plain step dictionaries
such as ``{"name": "noise", "sigma": 6}``, which is how profiles describe them.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.random import Generator
from PIL import Image, ImageFilter

WHITE = 255
DARK_THRESHOLD = 128
EffectFn = Callable[..., Image.Image]


def tilt(img: Image.Image, rng: Generator, max_degrees: float) -> Image.Image:
    """Rotate by a random angle in ``[-max_degrees, max_degrees]``, keeping the size."""
    angle = float(rng.uniform(-max_degrees, max_degrees))
    return img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=WHITE)


def blur(img: Image.Image, rng: Generator, radius: float) -> Image.Image:
    """Soften edges with a Gaussian blur (``rng`` is unused, kept for the common signature)."""
    del rng
    return img.filter(ImageFilter.GaussianBlur(radius=radius))


def noise(img: Image.Image, rng: Generator, sigma: float) -> Image.Image:
    """Add grey speckle with a Gaussian distribution of standard deviation ``sigma``."""
    arr = np.asarray(img, dtype=np.float32)
    jitter = rng.standard_normal(arr.shape, dtype=np.float32) * np.float32(sigma)
    return _from_array(arr + jitter)


def grey_background(img: Image.Image, rng: Generator, level: int) -> Image.Image:
    """Map white paper to ``level`` (a grey background, like a photo of a page); ink stays dark."""
    del rng
    arr = np.asarray(img, dtype=np.float32)
    return _from_array(arr * (float(level) / WHITE))


def faded_ink(img: Image.Image, rng: Generator, strength: float) -> Image.Image:
    """Lighten dark pixels towards white; pixels at or above mid-grey are unchanged."""
    del rng
    arr = np.asarray(img, dtype=np.float32)
    lightened = arr + (WHITE - arr) * np.float32(strength)
    return _from_array(np.where(arr < DARK_THRESHOLD, lightened, arr))


def jpeg(img: Image.Image, rng: Generator, quality: int) -> Image.Image:
    """Encode as JPEG with ``quality`` and decode again, adding compression artefacts."""
    del rng
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=quality)
    buffer.seek(0)
    with Image.open(buffer) as decoded:
        return decoded.convert("L")


EFFECTS: dict[str, EffectFn] = {
    "tilt": tilt,
    "blur": blur,
    "noise": noise,
    "grey_background": grey_background,
    "faded_ink": faded_ink,
    "jpeg": jpeg,
}


def check_steps(steps: Sequence[Mapping[str, Any]]) -> None:
    """Raise ``ValueError`` if a step has no name or names an unknown effect."""
    for step in steps:
        name = step.get("name")
        if not isinstance(name, str):
            raise ValueError(f"effect step has no name: {dict(step)!r}")
        if name not in EFFECTS:
            raise ValueError(f"unknown effect {name!r}")


def apply_effects(
    img: Image.Image, steps: Sequence[Mapping[str, Any]], rng: Generator
) -> Image.Image:
    """Apply ``steps`` in order; each step is ``{"name": ..., **params}``."""
    check_steps(steps)
    current = img
    for step in steps:
        params = {key: value for key, value in step.items() if key != "name"}
        current = EFFECTS[str(step["name"])](current, rng, **params)
    return current


def _from_array(arr: np.ndarray) -> Image.Image:
    """Clip a float array to 0-255 and return it as a greyscale image."""
    clipped = np.clip(np.rint(arr), 0, WHITE).astype(np.uint8)
    return Image.fromarray(clipped)
