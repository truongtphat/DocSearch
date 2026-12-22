"""The text lines of the Overview tiles (M14-T14): the file kinds and the file states, as text.

The donut charts are gone (D-103); their numbers stay here as plain text. Every word comes from the
catalog; the numbers come from :class:`Overview` unchanged.
"""

from __future__ import annotations

from docsearch.domain.enums import FileKind
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.overview_vm import Overview, kind_count
from docsearch.gui.widgets.card import format_count


def files_caption(overview: Overview, catalog: Catalog) -> str:
    """The caption of the Files tile: the counts by kind; "other" only when it is not zero."""
    t = catalog.t
    counts = {
        "pdf": format_count(kind_count(overview, FileKind.PDF)),
        "word": format_count(kind_count(overview, FileKind.DOCX)),
        "excel": format_count(kind_count(overview, FileKind.XLSX)),
    }
    other = kind_count(overview, FileKind.UNKNOWN)
    if other == 0:
        return t("overview.files_caption", **counts)
    return t("overview.files_caption_other", **counts, other=format_count(other))


def state_line(overview: Overview, catalog: Catalog) -> str:
    """A muted line listing the file states that have files, with their counts; "" when none."""
    parts = [
        f"{catalog.t(f'bucket.{state.value}')}: {format_count(count)}"
        for state, count in overview.by_state
    ]
    if not parts:
        return ""
    return catalog.t("overview.states", states=" · ".join(parts))
