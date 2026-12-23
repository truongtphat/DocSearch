"""Fields read from contracts and from invoices without XML: domain objects (M15-T01, D-114).

Values come from rules over the text or OCR of a page, so every read value carries a level
(``sure`` or ``check``) and the reasons for it. A person's answer (confirm, correct, reject) is
kept beside the read value and never replaces it. Amounts are always ``Decimal``, never
``float``. A missing field is simply absent from the record. ``__post_init__`` only validates,
and no error message contains document text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from docsearch.domain.preview import Highlight

type FieldValue = str | date | Decimal

_NAME_RE = re.compile(r"[a-z][a-z0-9_]*")


class DocumentType(StrEnum):
    """Kind of document a record describes. Stored in the database: never rename a value."""

    CONTRACT = "contract"
    INVOICE = "invoice"


class RecordSource(StrEnum):
    """Where the page text came from. Stored in the database: never rename a value."""

    TEXT = "text"
    SCAN = "scan"
    WORD = "word"


class FieldLevel(StrEnum):
    """How sure DocSearch is of a read value. Stored in the database: never rename a value."""

    SURE = "sure"
    CHECK = "check"


class FieldState(StrEnum):
    """What a person did with a field. Stored in the database: never rename a value."""

    READ = "read"
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    REJECTED = "rejected"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_value(value: object) -> None:
    """Refuse anything that is not non-blank text, a date, or a finite Decimal."""
    if isinstance(value, datetime):
        raise ValueError("value must be a date, not a datetime")
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("text value must not be blank")
        return
    if isinstance(value, date):
        return
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("amount must be a finite Decimal")
        return
    raise ValueError("value must be text, a date or a Decimal")


@dataclass(frozen=True, slots=True)
class TextSpan:
    """Characters ``[start, end)`` of the page's original text.

    Attributes:
        start: Index of the first character, 0 or more.
        end: Index after the last character; greater than ``start``.
    """

    start: int
    end: int

    def __post_init__(self) -> None:
        if not (_is_int(self.start) and _is_int(self.end)):
            raise ValueError("span bounds must be integers")
        if not 0 <= self.start < self.end:
            raise ValueError("span must satisfy 0 <= start < end")


@dataclass(frozen=True, slots=True)
class ReadField:
    """One value read from a page, with where it was found and how sure DocSearch is.

    Attributes:
        name: Lower snake case field name, e.g. ``signing_date`` or ``party_name``.
        raw: The passage exactly as written on the page.
        value: The typed value.
        page: 1-based page number.
        level: ``sure`` or ``check``.
        index: 0-based position of a repeated field (party 0, party 1).
        span: Characters of the page text, when the text layer gave them.
        box: Where the passage is on the page, as fractions of the page.
        reasons: Lower snake case codes saying why the level is what it is.
    """

    name: str
    raw: str
    value: FieldValue
    page: int
    level: FieldLevel
    index: int = 0
    span: TextSpan | None = None
    box: Highlight | None = None
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not _NAME_RE.fullmatch(self.name):
            raise ValueError("field name must be lower snake case")
        if any(not _NAME_RE.fullmatch(reason) for reason in self.reasons):
            raise ValueError("reason codes must be lower snake case")
        if not self.raw.strip():
            raise ValueError("raw passage must not be blank")
        if not (_is_int(self.page) and self.page >= 1):
            raise ValueError("page must be 1 or more")
        if not (_is_int(self.index) and self.index >= 0):
            raise ValueError("index must be 0 or more")
        if self.span is None and self.box is None:
            raise ValueError("a field needs a span or a box")
        _check_value(self.value)

    @property
    def key(self) -> tuple[str, int]:
        """Identity of the field inside a record: ``(name, index)``."""
        return (self.name, self.index)


@dataclass(frozen=True, slots=True)
class FieldAnswer:
    """What a person said about a field. Kept beside the read value, never over it.

    Attributes:
        state: ``confirmed``, ``corrected`` or ``rejected``.
        answered_at: When the answer was given; timezone-aware.
        value: The person's value; set only for ``corrected``.
    """

    state: FieldState
    answered_at: datetime
    value: FieldValue | None = None

    def __post_init__(self) -> None:
        if self.state is FieldState.READ:
            raise ValueError("an answer must be confirmed, corrected or rejected")
        if (self.state is FieldState.CORRECTED) != (self.value is not None):
            raise ValueError("only a corrected answer carries a value")
        if self.value is not None:
            _check_value(self.value)
        if not isinstance(self.answered_at, datetime) or self.answered_at.utcoffset() is None:
            raise ValueError("answer time must be timezone-aware")


@dataclass(frozen=True, slots=True)
class DocumentField:
    """A read field and the person's answer to it, if any.

    Attributes:
        read: The value as DocSearch read it.
        answer: What a person said about it, or None while nobody has answered.
    """

    read: ReadField
    answer: FieldAnswer | None = None

    def __post_init__(self) -> None:
        if self.answer is None or self.answer.value is None:
            return
        if type(self.answer.value) is not type(self.read.value):
            raise ValueError("corrected value must have the same type as the read value")

    @property
    def state(self) -> FieldState:
        """``read`` when nobody has answered, otherwise the answer's state."""
        return FieldState.READ if self.answer is None else self.answer.state

    @property
    def effective(self) -> FieldValue | None:
        """The value in use: the corrected value, None when rejected, else the read value."""
        if self.answer is None or self.answer.state is FieldState.CONFIRMED:
            return self.read.value
        if self.answer.state is FieldState.CORRECTED:
            return self.answer.value
        return None

    @property
    def is_settled(self) -> bool:
        """Whether the value may enter totals.

        A read value counts only at level ``sure``. A confirmed or corrected value always
        counts. A rejected value never counts.
        """
        if self.state is FieldState.READ:
            return self.read.level is FieldLevel.SURE
        return self.state in (FieldState.CONFIRMED, FieldState.CORRECTED)


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    """The fields of one file.

    Attributes:
        doc_type: Contract or invoice.
        source: Where the page text came from.
        rules_version: Version of the field rules that made the record, 1 or more.
        fields: The fields found; a missing field is simply not in the tuple.
    """

    doc_type: DocumentType
    source: RecordSource
    rules_version: int
    fields: tuple[DocumentField, ...] = ()

    def __post_init__(self) -> None:
        if not (_is_int(self.rules_version) and self.rules_version >= 1):
            raise ValueError("rules version must be 1 or more")
        keys = [item.read.key for item in self.fields]
        if len(set(keys)) != len(keys):
            raise ValueError("field keys must be unique within a record")

    def get(self, name: str, index: int = 0) -> DocumentField | None:
        """Return the field with this name and index, or None when it is missing."""
        for item in self.fields:
            if item.read.key == (name, index):
                return item
        return None

    def all_of(self, name: str) -> tuple[DocumentField, ...]:
        """Return every field with this name, ordered by index."""
        matching = [item for item in self.fields if item.read.name == name]
        return tuple(sorted(matching, key=lambda item: item.read.index))

    @property
    def needs_checking(self) -> bool:
        """True while some field is read at level ``check`` and nobody has answered it."""
        return any(
            item.state is FieldState.READ and item.read.level is FieldLevel.CHECK
            for item in self.fields
        )
