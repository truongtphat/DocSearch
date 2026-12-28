"""Gate set of the synthetic contracts (M15-T21): measured once, at the milestone gate.

Five contract families and two look-alikes, none of them a sale, service, labour, lease,
transport, maintenance or loan contract. They are written only when asked for
(``generate_contracts(splits=(Split.GATE,))`` or ``contracts --gate``), and the guard keeps
them out of product code and rule tests. Family ids carry the ``gt_`` prefix so that
no quoted id can match a word that product code uses. The families live in ``contract_gate_trade``,
``contract_gate_subcontract``, ``contract_gate_ties`` and ``contract_gate_look``; shared clauses in
``contract_gate_text``. The contracts were rewritten in M15-T43 (signatures, articles,
representatives).
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.contract_gate_look import debt_minutes, quotation
from docsearch_testkit.contract_gate_subcontract import subcontract
from docsearch_testkit.contract_gate_ties import amendment, partnership
from docsearch_testkit.contract_gate_trade import agency, distribution
from docsearch_testkit.contract_parts import Family
from docsearch_testkit.field_truth import Split

GATE_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("gt_agency", Split.GATE, agency),
    Family("gt_distribution", Split.GATE, distribution),
    Family("gt_subcontract", Split.GATE, subcontract),
    Family("gt_partnership", Split.GATE, partnership),
    Family("gt_amendment", Split.GATE, amendment),
)
GATE_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    Family("gt_quotation", Split.GATE, quotation),
    Family("gt_debt_minutes", Split.GATE, debt_minutes),
)
