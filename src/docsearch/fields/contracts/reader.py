"""The contract reader (M15-T08): claims a contract from its text and reads its fields.

``recognise`` is ``is_contract`` (title and supporting signs). ``read`` finds every field of the
contract in one pass over the finds of ``context.build_context`` and returns the fields in a fixed
order: heading, parties, value and currency, period, payment. A field with nothing to read is
absent. Levels come only from ``judge``. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from docsearch.domain.document_fields import DocumentType, ReadField
from docsearch.fields.base import DocumentText
from docsearch.fields.contracts.context import build_context
from docsearch.fields.contracts.heading import read_heading
from docsearch.fields.contracts.parties import read_parties
from docsearch.fields.contracts.payment import read_payment
from docsearch.fields.contracts.period import read_period
from docsearch.fields.contracts.value import read_value
from docsearch.fields.doc_type import is_contract


class ContractReader:
    """The reader of contracts: one document type, registered once in the container."""

    doc_type: DocumentType = DocumentType.CONTRACT

    def recognise(self, doc: DocumentText) -> bool:
        """True when the title names a contract and the first pages carry enough signs."""
        return is_contract(doc)

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        """Every field of the contract, in the order of the module text."""
        ctx = build_context(doc)
        fields: list[ReadField] = []
        fields += read_heading(ctx)
        fields += read_parties(ctx)
        fields += read_value(ctx)
        fields += read_period(ctx)
        fields += read_payment(ctx)
        return tuple(fields)
