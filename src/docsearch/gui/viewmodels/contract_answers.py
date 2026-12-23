"""The outcome of one answer to a read field, as the contracts view needs it (M15-T11).

An answer either gives the field as it now stands, or is refused with a code (``FieldAnswerError``),
or fails for another reason (logged by class name only). The view shows a catalog text chosen by
the code, never the English message. Nothing here logs a value.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from docsearch.common.errors import DocSearchError, FieldAnswerCode, FieldAnswerError
from docsearch.domain.document_fields import DocumentField

ANSWER_FAILED: Final = "contracts.answer_failed"
_ANSWER_KEY_PREFIX: Final = "contracts.answer_"

_LOG = logging.getLogger(__name__)


def answer_key(code: FieldAnswerCode) -> str:
    """The catalog key of the text that says why an answer was refused."""
    return f"{_ANSWER_KEY_PREFIX}{code.value}"


@dataclass(frozen=True, slots=True)
class AnswerOutcome:
    """What an answer gave: the field after it, or why it was refused or failed."""

    field: DocumentField | None = None
    code: FieldAnswerCode | None = None
    failed: bool = False

    @property
    def error_key(self) -> str | None:
        """The catalog key of the refusal or failure; None when the answer worked."""
        if self.code is not None:
            return answer_key(self.code)
        return ANSWER_FAILED if self.failed else None


def answer_outcome(action: Callable[[], DocumentField]) -> AnswerOutcome:
    """Run one answer; a refusal or a failure is returned, never raised."""
    try:
        return AnswerOutcome(field=action())
    except FieldAnswerError as exc:
        return AnswerOutcome(code=exc.code)
    except DocSearchError as exc:
        _LOG.warning("contract answer failed: %s", type(exc).__name__)
        return AnswerOutcome(failed=True)
