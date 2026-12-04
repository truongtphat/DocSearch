"""Tests for the settings model defaults and immutability."""

from __future__ import annotations

import dataclasses

import pytest

from docsearch.config.loader import default_settings, validate_settings
from docsearch.config.settings import (
    KNOWN_LANGUAGES,
    ClassifySettings,
    ConfidenceSettings,
    Settings,
)
from docsearch.domain.enums import OcrMode


def test_defaults_are_valid() -> None:
    settings = default_settings()

    assert settings == Settings()
    assert settings.roots == ()
    assert settings.include_globs == ("*.pdf", "*.docx", "*.doc")
    assert settings.ocr_mode is OcrMode.INDEX_ONLY
    assert settings.workers == 2
    assert settings.ocr_dpi == 300
    assert settings.data_dir is None
    assert settings.classify == ClassifySettings(min_text_chars=25, mixed_image_coverage=0.30)
    assert settings.confidence == ConfidenceSettings(good_min=85.0, fair_min=65.0)
    validate_settings(settings)


def test_known_languages_are_vi_and_en() -> None:
    assert frozenset({"vi", "en"}) == KNOWN_LANGUAGES


def test_settings_are_frozen() -> None:
    settings = Settings()

    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.workers = 8  # type: ignore[misc]  # intentional: proves immutability


def test_settings_are_hashable() -> None:
    assert hash(Settings()) == hash(Settings())
