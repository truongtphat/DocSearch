"""Fixtures of the agent suites (M12-T08): one indexed corpus per module, and a log capture."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.common.logging import close_logging, setup_logging
from tests.integration.agents._agent_index import AgentIndex, build_agent_index

LOG_LOGGER = "docsearch"


@pytest.fixture(scope="module")
def agent_index(tmp_path_factory: pytest.TempPathFactory) -> AgentIndex:
    """The corpus generated, indexed and OCR'd once for every suite file."""
    return build_agent_index(tmp_path_factory.mktemp("agent_index"))


@pytest.fixture
def log_dir(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> Iterator[Path]:
    """File logging into ``tmp_path/logs`` at DEBUG, with caplog at DEBUG for ``docsearch``."""
    folder = tmp_path / "logs"
    caplog.set_level(logging.DEBUG, logger=LOG_LOGGER)
    setup_logging(folder, level=logging.DEBUG)
    try:
        yield folder
    finally:
        close_logging()
