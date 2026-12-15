"""Tests for loading, validating and writing config.toml."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.common.paths import CONFIG_FILE_NAME, ENV_DATA_DIR
from docsearch.config.loader import (
    default_settings,
    load_settings,
    validate_settings,
    write_settings,
)
from docsearch.config.settings import (
    AgentSettings,
    ClassifySettings,
    ConfidenceSettings,
    Settings,
)
from docsearch.domain.enums import OcrMode

CUSTOM = Settings(
    roots=(Path("D:/Tài liệu"), Path("E:/Hồ sơ/2021")),
    include_globs=("*.pdf", "*.docx"),
    exclude_globs=("*.tmp", "~$*"),
    excluded_folders=("Archive", "$RECYCLE.BIN"),
    workers=4,
    ocr_mode=OcrMode.INDEX_AND_COPY,
    ocr_dpi=600,
    tessdata_model="fast",
    languages=("en",),
    ui_language="en",
    data_dir=Path("D:/DocSearch Data"),
    classify=ClassifySettings(min_text_chars=40, mixed_image_coverage=0.5),
    confidence=ConfidenceSettings(good_min=90.5, fair_min=70.0),
)


def test_round_trip_default_and_custom(tmp_path: Path) -> None:
    default_file = tmp_path / "default" / CONFIG_FILE_NAME
    custom_file = tmp_path / "custom" / CONFIG_FILE_NAME

    write_settings(Settings(), default_file)
    write_settings(CUSTOM, custom_file)

    assert load_settings(default_file) == Settings()
    loaded = load_settings(custom_file)
    assert loaded == CUSTOM
    assert all(isinstance(root, Path) for root in loaded.roots)
    assert loaded.roots[0] == Path("D:/Tài liệu")
    assert isinstance(loaded.languages, tuple)
    assert isinstance(loaded.data_dir, Path)


def test_nightly_check_settings_round_trip(tmp_path: Path) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    write_settings(Settings(nightly_enabled=True, nightly_time="23:15"), path)

    loaded = load_settings(path)

    assert loaded.nightly_enabled is True
    assert loaded.nightly_time == "23:15"


@pytest.mark.parametrize("days", [30, 90, 120])
def test_log_keep_days_round_trip(tmp_path: Path, days: int) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    write_settings(Settings(log_keep_days=days), path)

    assert load_settings(path).log_keep_days == days


def test_logs_are_kept_90_days_by_default() -> None:
    assert Settings().log_keep_days == 90


def test_nightly_check_is_off_at_two_by_default() -> None:
    assert Settings().nightly_enabled is False
    assert Settings().nightly_time == "02:00"


def test_missing_file_returns_defaults(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "absent.toml") == Settings()


def test_load_default_path_uses_data_dir_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "data"))
    assert load_settings() == Settings()

    write_settings(CUSTOM, tmp_path / "data" / CONFIG_FILE_NAME)

    assert load_settings() == CUSTOM


def test_unknown_key_warns_and_is_ignored(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text(
        'secret_setting = "hunter2-value"\nworkers = 3\n[classify]\nbogus_flag = 99\n',
        encoding="utf-8",
    )

    with caplog.at_level(logging.WARNING, logger="docsearch.config"):
        loaded = load_settings(path)

    assert loaded == Settings(workers=3)
    messages = [record.getMessage() for record in caplog.records]
    assert any("secret_setting" in message for message in messages)
    assert any("classify.bogus_flag" in message for message in messages)
    assert all("hunter2-value" not in message and "99" not in message for message in messages)


@pytest.mark.parametrize(
    ("toml_text", "key"),
    [
        ("workers = 0\n", "workers"),
        ("workers = 33\n", "workers"),
        ('workers = "two"\n', "workers"),
        ("workers = true\n", "workers"),
        ("ocr_dpi = 149\n", "ocr_dpi"),
        ('tessdata_model = "medium"\n', "tessdata_model"),
        ("languages = []\n", "languages"),
        ('languages = ["fr"]\n', "languages"),
        ('ui_language = "de"\n', "ui_language"),
        ('ocr_mode = "sometimes"\n', "ocr_mode"),
        ("ocr_mode = 3\n", "ocr_mode"),
        ("[classify]\nmin_text_chars = 0\n", "classify.min_text_chars"),
        ("[classify]\nmixed_image_coverage = 0\n", "classify.mixed_image_coverage"),
        ("[classify]\nmixed_image_coverage = 1.5\n", "classify.mixed_image_coverage"),
        ('roots = "D:/x"\n', "roots"),
        ("classify = 3\n", "classify"),
        ("[confidence]\ngood_min = 101\n", "confidence.good_min"),
        ("[confidence]\ngood_min = -5\n", "confidence.good_min"),
        ('[confidence]\ngood_min = "high"\n', "confidence.good_min"),
        ("[confidence]\nfair_min = -1\n", "confidence.fair_min"),
        ("[confidence]\nfair_min = 85\n", "confidence.good_min"),  # equal to good_min
        ("[confidence]\ngood_min = 60\n", "confidence.good_min"),  # below fair_min 65
        ("confidence = 3\n", "confidence"),
        ('nightly_time = "25:00"\n', "nightly_time"),
        ('nightly_time = "2:00"\n', "nightly_time"),
        ("nightly_time = 200\n", "nightly_time"),
        ('nightly_enabled = "yes"\n', "nightly_enabled"),
        ("log_keep_days = 60\n", "log_keep_days"),
        ('log_keep_days = "90"\n', "log_keep_days"),
    ],
)
def test_invalid_values_name_the_key(tmp_path: Path, toml_text: str, key: str) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text(toml_text, encoding="utf-8")

    with pytest.raises(ConfigError) as info:
        load_settings(path)

    assert info.value.message.startswith(f"{key}:")


@pytest.mark.parametrize(
    "thresholds",
    [
        ConfidenceSettings(good_min=85.0, fair_min=65.0),
        ConfidenceSettings(good_min=100.0, fair_min=0.0),  # the widest valid range
        ConfidenceSettings(good_min=50.0, fair_min=49.5),
    ],
)
def test_valid_confidence_thresholds_round_trip(
    tmp_path: Path, thresholds: ConfidenceSettings
) -> None:
    target = tmp_path / CONFIG_FILE_NAME
    settings = Settings(confidence=thresholds)

    write_settings(settings, target)

    assert load_settings(target).confidence == thresholds


def test_default_confidence_thresholds_are_85_and_65() -> None:
    assert default_settings().confidence == ConfidenceSettings(good_min=85.0, fair_min=65.0)


@pytest.mark.parametrize(
    ("thresholds", "key"),
    [
        (ConfidenceSettings(good_min=50.0, fair_min=50.0), "confidence.good_min"),
        (ConfidenceSettings(good_min=100.1, fair_min=65.0), "confidence.good_min"),
        (ConfidenceSettings(good_min=85.0, fair_min=-0.1), "confidence.fair_min"),
        (ConfidenceSettings(good_min=float("nan"), fair_min=65.0), "confidence.good_min"),
    ],
)
def test_validate_rejects_bad_confidence_thresholds(
    thresholds: ConfidenceSettings, key: str
) -> None:
    with pytest.raises(ConfigError) as info:
        validate_settings(Settings(confidence=thresholds))

    assert info.value.message.startswith(f"{key}:")


def test_validate_settings_rejects_bad_object() -> None:
    with pytest.raises(ConfigError) as info:
        validate_settings(Settings(workers=0))

    assert info.value.message.startswith("workers:")


def test_bad_toml_syntax_mentions_file(tmp_path: Path) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text("workers = \n", encoding="utf-8")

    with pytest.raises(ConfigError) as info:
        load_settings(path)

    assert info.value.message.startswith("invalid TOML")
    assert info.value.path == path
    assert CONFIG_FILE_NAME in str(info.value)


def test_write_is_atomic_and_creates_parent(tmp_path: Path) -> None:
    target = tmp_path / "new" / "nested" / CONFIG_FILE_NAME

    write_settings(CUSTOM, target)

    assert load_settings(target) == CUSTOM
    assert [entry.name for entry in target.parent.iterdir()] == [CONFIG_FILE_NAME]


def test_failed_write_removes_temp_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / CONFIG_FILE_NAME

    def refuse_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(os, "replace", refuse_replace)

    with pytest.raises(ConfigError) as info:
        write_settings(Settings(), target)

    assert info.value.path == target
    assert list(tmp_path.iterdir()) == []


def test_write_rejects_invalid_settings(tmp_path: Path) -> None:
    target = tmp_path / CONFIG_FILE_NAME

    with pytest.raises(ConfigError):
        write_settings(Settings(ocr_dpi=50), target)

    assert not target.exists()


def test_missing_agents_section_gives_defaults(tmp_path: Path) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text("workers = 3\n", encoding="utf-8")

    loaded = load_settings(path)

    assert loaded.agents == AgentSettings()
    assert loaded.agents.enabled is False
    assert loaded.agents.warning_version == 0


def test_agents_section_round_trip(tmp_path: Path) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    settings = Settings(agents=AgentSettings(enabled=True, warning_version=1))

    write_settings(settings, path)

    text = path.read_text(encoding="utf-8")
    assert "[agents]\nenabled = true\nwarning_version = 1\n" in text
    assert load_settings(path).agents == AgentSettings(enabled=True, warning_version=1)


@pytest.mark.parametrize(
    "body",
    ["warning_version = -1\n", 'warning_version = "x"\n'],
    ids=["negative", "text"],
)
def test_bad_agents_warning_version_names_the_key(tmp_path: Path, body: str) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text(f"[agents]\n{body}", encoding="utf-8")

    with pytest.raises(ConfigError, match=r"agents\.warning_version"):
        load_settings(path)


def test_unknown_agents_key_is_warned_not_an_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / CONFIG_FILE_NAME
    path.write_text("[agents]\nenabled = false\nmystery = 1\n", encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="docsearch.config"):
        loaded = load_settings(path)

    assert loaded.agents == AgentSettings()
    assert "agents.mystery" in caplog.text
