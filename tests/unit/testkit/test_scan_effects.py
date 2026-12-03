"""Tests for the scan damage effects: each changes the page, keeps its size, and is repeatable."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from numpy.random import Generator, default_rng
from PIL import Image, ImageDraw

from docsearch_testkit.scan_effects import EFFECTS, apply_effects, blur, faded_ink, tilt

EFFECT_PARAMS: dict[str, dict[str, Any]] = {
    "tilt": {"max_degrees": 2.0},
    "blur": {"radius": 1.0},
    "noise": {"sigma": 10.0},
    "grey_background": {"level": 200},
    "faded_ink": {"strength": 0.5},
    "jpeg": {"quality": 50},
}


def _sample_page(width: int = 160, height: int = 220) -> Image.Image:
    """A white page with dark horizontal bars standing in for text lines."""
    img = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(img)
    for top in range(10, height - 10, 12):
        draw.rectangle([15, top, width - 15, top + 4], fill=30)
    return img


def _pixels(img: Image.Image) -> np.ndarray:
    return np.asarray(img, dtype=np.int32)


def test_effect_params_cover_every_registered_effect() -> None:
    assert set(EFFECT_PARAMS) == set(EFFECTS)


@pytest.mark.parametrize("name", sorted(EFFECTS))
def test_each_effect_changes_image_and_keeps_size(name: str) -> None:
    img = _sample_page()
    out = EFFECTS[name](img, default_rng(42), **EFFECT_PARAMS[name])
    assert out.size == img.size
    assert out.mode == "L"
    assert out.tobytes() != img.tobytes()


@pytest.mark.parametrize("name", sorted(EFFECTS))
def test_effects_deterministic(name: str) -> None:
    img = _sample_page()
    first = EFFECTS[name](img, default_rng(7), **EFFECT_PARAMS[name])
    second = EFFECTS[name](img, default_rng(7), **EFFECT_PARAMS[name])
    assert first.tobytes() == second.tobytes()


def test_noise_depends_on_seed() -> None:
    img = _sample_page()
    one = EFFECTS["noise"](img, default_rng(1), sigma=10.0)
    two = EFFECTS["noise"](img, default_rng(2), sigma=10.0)
    assert one.tobytes() != two.tobytes()


def test_tilt_fills_corners_with_white() -> None:
    black = Image.new("L", (120, 120), 0)
    out = tilt(black, default_rng(3), max_degrees=10.0)
    assert out.getpixel((0, 0)) == 255
    assert out.getpixel((119, 119)) == 255


def test_blur_smooths_a_sharp_edge() -> None:
    edge = Image.new("L", (40, 10), 255)
    edge.paste(0, (0, 0, 20, 10))
    out = blur(edge, default_rng(0), radius=2.0)
    assert 0 < out.getpixel((20, 5)) < 255


def test_faded_ink_lightens_only_dark_pixels() -> None:
    img = Image.new("L", (2, 1))
    img.putdata([0, 200])
    out = faded_ink(img, default_rng(0), strength=0.5)
    assert out.getpixel((0, 0)) == 128
    assert out.getpixel((1, 0)) == 200


def test_apply_effects_runs_steps_in_order() -> None:
    img = _sample_page()
    steps: list[dict[str, Any]] = [
        {"name": "blur", "radius": 1.0},
        {"name": "noise", "sigma": 5.0},
    ]
    chained = apply_effects(img, steps, default_rng(11))
    manual_rng = default_rng(11)
    manual = EFFECTS["noise"](EFFECTS["blur"](img, manual_rng, radius=1.0), manual_rng, sigma=5.0)
    assert chained.tobytes() == manual.tobytes()


def test_apply_effects_with_no_steps_returns_input() -> None:
    img = _sample_page()
    out = apply_effects(img, [], default_rng(0))
    assert out.tobytes() == img.tobytes()


def test_apply_effects_rejects_unknown_effect() -> None:
    with pytest.raises(ValueError, match="nope"):
        apply_effects(_sample_page(), [{"name": "nope"}], default_rng(0))


def test_rng_is_used_by_random_effects() -> None:
    img = _sample_page()
    rng: Generator = default_rng(5)
    before = rng.bit_generator.state
    tilt(img, rng, max_degrees=1.0)
    assert rng.bit_generator.state != before
