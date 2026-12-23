"""The answers to a field of the selected contract, as the contracts view model runs them (M15-T11).

The flow owns the answer state the screen shows: whether an answer runs, the typed text of a
correction that was refused, and the catalog key and field of a refusal. It asks the view model to
read the list again and, when the contract still shows, its detail again. An answer that ends after
the selection changed updates the list only; a refusal of such an answer changes nothing on screen.
No Qt. Nothing here logs a value.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.common.errors import FieldAnswerCode
from docsearch.domain.document_fields import DocumentField, FieldValue
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.contract_answers import AnswerOutcome, answer_outcome
from docsearch.gui.viewmodels.contract_ports import ContractAnswers, FieldKey

type _Answer = Callable[[int, FieldValue | None], DocumentField]


class AnswerFlow:
    """Runs one answer at a time for the selected contract and keeps what the screen shows of it."""

    def __init__(
        self,
        answers: ContractAnswers,
        runner: Runner,
        *,
        field_of: Callable[[FieldKey], DocumentField | None],
        selected_id: Callable[[], int | None],
        reread_list: Callable[[], None],
        reread_detail: Callable[[int], None],
        notice: Callable[[bool], None],
        publish: Callable[[], None],
    ) -> None:
        self._answers = answers
        self._runner = runner
        self._field_of = field_of
        self._selected_id = selected_id
        self._reread_list = reread_list
        self._reread_detail = reread_detail
        self._notice = notice
        self._publish = publish
        self._answering = False
        self._text = ""
        self._error: str | None = None
        self._error_key: FieldKey | None = None

    @property
    def answering(self) -> bool:
        """True while an answer runs; a second answer is ignored meanwhile."""
        return self._answering

    @property
    def text(self) -> str:
        """The value typed for a correction that was refused; kept until one works."""
        return self._text

    @property
    def error(self) -> str | None:
        """Catalog key of the last refused answer, or None."""
        return self._error

    @property
    def error_key(self) -> FieldKey | None:
        """The field the refused answer was about, or None."""
        return self._error_key

    def forget(self) -> None:
        """The selection changed: the text and the refusal of the old contract are dropped."""
        self._text = ""
        self._error = None
        self._error_key = None

    def confirm(self, key: FieldKey) -> None:
        """Use the value as read, marked confirmed."""
        self._answer(key, lambda rid, seen: self._answers.confirm(rid, key, seen=seen))

    def correct(self, key: FieldKey, text: str) -> None:
        """Store ``text`` as the value in use; a refusal keeps ``text`` for the person to fix."""
        self._answer(
            key,
            lambda rid, seen: self._answers.correct(rid, key, text, seen=seen),
            typed=text,
        )

    def reject(self, key: FieldKey) -> None:
        """Reject the value as read: it then counts nowhere."""
        self._answer(key, lambda rid, seen: self._answers.reject(rid, key, seen=seen))

    def undo(self, key: FieldKey) -> None:
        """Remove the answer: the value as read is in use again."""
        self._answer(key, lambda rid, _seen: self._answers.undo(rid, key))

    def _answer(self, key: FieldKey, act: _Answer, *, typed: str | None = None) -> None:
        field = self._field_of(key)
        record_id = self._selected_id()
        if self._answering or field is None or record_id is None:
            return
        seen = field.read.value
        self._answering = True
        self._notice(False)  # the message of an earlier answer is not about this one
        if typed is not None:
            self._text = typed
        self._publish()
        self._runner(
            lambda: answer_outcome(lambda: act(record_id, seen)),
            lambda outcome: self._apply(record_id, key, outcome),
        )

    def _apply(self, record_id: int, key: FieldKey, outcome: AnswerOutcome) -> None:
        self._answering = False
        if outcome.field is None:
            self._refused(record_id, key, outcome)
        else:
            self._saved(record_id)
        self._publish()

    def _saved(self, record_id: int) -> None:
        """Read the list and its totals again, and the detail when it still shows the contract."""
        self._text = ""
        self._error = None
        self._error_key = None
        self._notice(True)
        self._reread_list()
        if self._selected_id() == record_id:
            self._reread_detail(record_id)

    def _refused(self, record_id: int, key: FieldKey, outcome: AnswerOutcome) -> None:
        """A refusal changes nothing; it is shown only on the contract it was about."""
        if self._selected_id() != record_id:
            return
        self._error = outcome.error_key
        self._error_key = key
        if outcome.code is FieldAnswerCode.READ_AGAIN:
            self._reread_detail(record_id)
