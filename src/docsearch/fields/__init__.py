"""Field readers (M15-T04, D-114): the reader protocol, its registry and the contract decision.

A reader claims a document from its page text and reads its fields. Two claims give no record.
Readers are registered by constructor injection; ``is_contract`` decides the contract type.
Layer: infrastructure. Depends on ``text``, ``domain``, ``config`` and ``common`` only.
"""

from __future__ import annotations

from docsearch.fields.base import (
    RULES_VERSION,
    DocumentReader,
    DocumentReaderRegistry,
    DocumentText,
    FieldReaderError,
    PageText,
)
from docsearch.fields.doc_type import is_contract

__all__ = [
    "RULES_VERSION",
    "DocumentReader",
    "DocumentReaderRegistry",
    "DocumentText",
    "FieldReaderError",
    "PageText",
    "is_contract",
]
