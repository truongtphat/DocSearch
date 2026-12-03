"""Application logging to a rotating file.

Rule: log paths and reason codes, never document text. A record that carries the
``TEXT_FLAG`` extra attribute is dropped by ``NoDocumentTextFilter`` as a safety net.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE_NAME = "docsearch.log"
TEXT_FLAG = "contains_document_text"
_LOGGER_NAME = "docsearch"
_MAX_BYTES = 5_000_000
_BACKUP_COUNT = 5
_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


class NoDocumentTextFilter(logging.Filter):
    """Reject any record flagged as containing document text."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Return False when the record carries ``TEXT_FLAG`` set to a true value."""
        return not getattr(record, TEXT_FLAG, False)


def _has_handler_for(logger: logging.Logger, target: str) -> bool:
    return any(
        isinstance(handler, RotatingFileHandler) and handler.baseFilename == target
        for handler in logger.handlers
    )


def setup_logging(log_dir: Path, *, level: int = logging.INFO) -> logging.Logger:
    """Configure the ``docsearch`` logger to write to ``log_dir/LOG_FILE_NAME``.

    Calling it again for the same directory adds no second handler.
    """
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)
    target = str(log_dir / LOG_FILE_NAME)
    if _has_handler_for(logger, target):
        return logger
    handler = RotatingFileHandler(
        target, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler.addFilter(NoDocumentTextFilter())
    logger.addHandler(handler)
    return logger
