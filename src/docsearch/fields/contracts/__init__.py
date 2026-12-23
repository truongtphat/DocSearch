"""Contract reader (M15-T08): the first real ``DocumentReader``, built on the finders of M15-T05.

``ContractReader`` claims a contract and reads its fields: title, contract number, appendix
reference, signing date, parties, contract value and currency, start and end dates, duration and
payment terms. Each field has a page and a span. Layer: infrastructure (fields); it imports only
``text``, ``domain``, ``config`` and ``common`` besides its own package.
"""

from __future__ import annotations

from docsearch.fields.contracts.reader import ContractReader

__all__ = ["ContractReader"]
