"""The detail pane of the Contracts screen (M15-T23): one contract in full, from the view model.

The pane itself is the shared :class:`RecordDetailPane` (M15-T36); this module only gives it the
Contracts screen's header, words and object names. Its behaviour is described there: the header
and the fields card, the answer bar below, the chosen field, the keys and the focus rules.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtWidgets import QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    CONTRACT_CONFIRM,
    CONTRACT_CORRECT,
    CONTRACT_CORRECTION,
    CONTRACT_FIELDS,
    CONTRACT_REJECT,
    CONTRACT_UNDO,
)
from docsearch.gui.viewmodels.contract_views import ContractDetailView
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.answer_bar import BarNames, BarTexts
from docsearch.gui.views.contract_header import ContractHeader
from docsearch.gui.views.record_detail_pane import RecordDetailPane
from docsearch.gui.views.record_pane_types import PaneNames, PaneTexts

CONTRACT_TEXTS: Final = PaneTexts(
    a11y_detail="contracts.a11y_detail",
    a11y_fields="contracts.a11y_fields",
    label_fields="contracts.label_fields",
    detail_hint="contracts.detail_hint",
    keys_hint="contracts.keys_hint",
    bar_none="contracts.bar_none",
    bar_chosen="contracts.bar_chosen",
    bar=BarTexts(
        correct_label="contracts.correct_label",
        correct_hint="contracts.correct_hint",
        a11y_correct="contracts.a11y_correct",
    ),
)
CONTRACT_NAMES: Final = PaneNames(
    fields=CONTRACT_FIELDS,
    bar=BarNames(
        confirm=CONTRACT_CONFIRM,
        correct=CONTRACT_CORRECT,
        reject=CONTRACT_REJECT,
        undo=CONTRACT_UNDO,
        correction=CONTRACT_CORRECTION,
    ),
)


def _contract_header(catalog: Catalog, parent: QWidget) -> ContractHeader:
    return ContractHeader(catalog, parent)


class ContractDetailPane(RecordDetailPane[ContractDetailView]):
    """The selected contract in full, its fields, and the answers to the chosen one below."""

    def __init__(
        self, vm: ContractsViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(
            vm,
            catalog,
            texts=CONTRACT_TEXTS,
            names=CONTRACT_NAMES,
            header_factory=_contract_header,
            open_file=vm.open_file,
            show_in_folder=vm.show_in_folder,
            parent=parent,
        )
