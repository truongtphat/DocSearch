# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Fake scans: image-only copies of set A documents with repeatable damage.

Each page is rendered to greyscale, damaged by the profile's effect steps, and placed on
a new page of the same size as a JPEG image with no text layer. The ground truth sidecar
is copied with ``profile`` set to the profile name, so accuracy can be measured per scan
quality.
"""

from __future__ import annotations

import io
import tomllib
import zlib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from numpy.random import Generator
from PIL import Image

from docsearch_testkit.scan_effects import apply_effects, check_steps
from docsearch_testkit.truth import read_truth, write_truth

PROFILES_PATH = Path(__file__).with_name("profiles.toml")
SCAN_JPEG_QUALITY = 95
SEED_SPREAD = 10_000


@dataclass(frozen=True)
class Profile:
    """A named scan quality: render resolution and the damage steps to apply."""

    name: str
    dpi: int
    steps: tuple[Mapping[str, Any], ...]


def load_profiles(path: Path | None = None) -> dict[str, Profile]:
    """Read the scan profiles from TOML; unknown effect names raise ``ValueError``."""
    with (path or PROFILES_PATH).open("rb") as handle:
        data: dict[str, Any] = tomllib.load(handle)
    return {name: _profile_from_table(name, table) for name, table in data.items()}


def _profile_from_table(name: str, table: Mapping[str, Any]) -> Profile:
    dpi = table.get("dpi")
    if not isinstance(dpi, int) or dpi <= 0:
        raise ValueError(f"profile {name!r}: dpi must be a positive integer")
    steps = tuple(dict(step) for step in table.get("steps", []))
    try:
        check_steps(steps)
    except ValueError as exc:
        raise ValueError(f"profile {name!r}: {exc}") from exc
    return Profile(name=name, dpi=dpi, steps=steps)


def make_scanned_copy(src_pdf: Path, dst_pdf: Path, profile: Profile, *, seed: int) -> None:
    """Write the image-only scan of ``src_pdf`` to ``dst_pdf`` plus its truth sidecar.

    Page ``i`` is damaged with a generator seeded by ``seed + i``. Pages are processed one
    at a time so that memory use does not grow with the document.
    """
    src_truth = read_truth(src_pdf)
    dst_pdf.parent.mkdir(parents=True, exist_ok=True)
    src = pymupdf.open(str(src_pdf))
    out = pymupdf.open()
    try:
        for index in range(src.page_count):
            page: pymupdf.Page = src[index]
            rng = np.random.default_rng(seed + index)
            _add_scanned_page(out, page, profile, rng)
        out.save(str(dst_pdf), garbage=3, deflate=True)
    finally:
        out.close()
        src.close()
    write_truth(dst_pdf, replace(src_truth, profile=profile.name))


def generate_scans(
    set_a_dir: Path, out_dir: Path, profiles: list[str], *, seed: int = 99
) -> list[Path]:
    """Scan every set A PDF with each named profile; return the written paths.

    Output layout is ``out_dir/<profile>/<same relative path>``. The per-document seed is
    ``seed + crc32(relative path) % 10000``, so it does not depend on Python's hash.
    """
    catalog = load_profiles()
    chosen = [_lookup_profile(catalog, name) for name in profiles]
    written: list[Path] = []
    for src in sorted(set_a_dir.rglob("*.pdf")):
        rel = src.relative_to(set_a_dir).as_posix()
        doc_seed = seed + zlib.crc32(rel.encode("utf-8")) % SEED_SPREAD
        for profile in chosen:
            dst = out_dir.joinpath(profile.name, *rel.split("/"))
            make_scanned_copy(src, dst, profile, seed=doc_seed)
            written.append(dst)
    return written


def _lookup_profile(catalog: Mapping[str, Profile], name: str) -> Profile:
    if name not in catalog:
        raise ValueError(f"unknown scan profile {name!r}")
    return catalog[name]


def _add_scanned_page(
    out: pymupdf.Document, page: pymupdf.Page, profile: Profile, rng: Generator
) -> None:
    rendered = _render_grey(page, profile.dpi)
    scanned = apply_effects(rendered, profile.steps, rng)
    new_page = out.new_page(width=page.rect.width, height=page.rect.height)
    new_page.insert_image(new_page.rect, stream=_encode_jpeg(scanned))


def _render_grey(page: pymupdf.Page, dpi: int) -> Image.Image:
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def _encode_jpeg(img: Image.Image) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=SCAN_JPEG_QUALITY)
    return buffer.getvalue()
