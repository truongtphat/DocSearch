"""Tests for privacy-safe logging setup."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.common.logging import (
    LOG_FILE_NAME,
    TEXT_FLAG,
    NoDocumentTextFilter,
    setup_logging,
)


@pytest.fixture
def logger_cleanup() -> Iterator[None]:
    yield
    logger = logging.getLogger("docsearch")
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


def test_text_flag_dropped(tmp_path: Path, logger_cleanup: None) -> None:
    logger = setup_logging(tmp_path)
    logger.info("secret-sentence-xyz", extra={TEXT_FLAG: True})
    logger.info("ordinary-line-abc")
    for handler in logger.handlers:
        handler.flush()
    content = (tmp_path / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "secret-sentence-xyz" not in content
    assert "ordinary-line-abc" in content


def test_normal_record_written(tmp_path: Path, logger_cleanup: None) -> None:
    logger = setup_logging(tmp_path)
    logger.warning("indexed path=%s", "folder/file.pdf")
    for handler in logger.handlers:
        handler.flush()
    content = (tmp_path / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "WARNING docsearch: indexed path=folder/file.pdf" in content


def test_setup_idempotent(tmp_path: Path, logger_cleanup: None) -> None:
    setup_logging(tmp_path)
    logger = setup_logging(tmp_path)
    assert len(logger.handlers) == 1


def test_filter_rejects_flagged_record() -> None:
    flagged = logging.LogRecord("docsearch", logging.INFO, __file__, 1, "x", None, None)
    setattr(flagged, TEXT_FLAG, True)
    plain = logging.LogRecord("docsearch", logging.INFO, __file__, 1, "y", None, None)
    filt = NoDocumentTextFilter()
    assert filt.filter(flagged) is False
    assert filt.filter(plain) is True
