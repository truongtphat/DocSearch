"""The text under the results list: the count of a search, a browse, or an error (M14-T06 split).

Pure functions of the search view model and the catalog; the search page draws the text.
"""

from __future__ import annotations

from docsearch.domain.search_spec import SortOrder
from docsearch.gui.i18n import Catalog
from docsearch.gui.i18n.plural import count_key, pair_key
from docsearch.gui.viewmodels.search_vm import SearchViewModel


def browse_message(search: SearchViewModel, catalog: Catalog) -> str:
    """The count and the order of a browse, or that no file matches (M11-T13)."""
    if search.total == 0:
        return catalog.t("results.browse_none")
    request = search.active_request
    newest = request is None or request.options.sort is not SortOrder.OLDEST
    order = catalog.t("results.order_newest" if newest else "results.order_oldest")
    key = count_key("results.browse_summary", search.total)
    return catalog.t(key, total=f"{search.total:,}", order=order)


def message_text(search: SearchViewModel, catalog: Catalog) -> str:
    error = search.error
    if error is not None:
        return catalog.t(error)
    if search.busy:
        return catalog.t("results.busy")
    if search.showing_browse:
        return browse_message(search, catalog)
    return results_message(search, catalog)


def results_message(search: SearchViewModel, catalog: Catalog) -> str:
    """The count of a typed search; nothing for a blank query or a text not searched yet."""
    if not search.query.strip():
        return ""
    if search.total == 0:
        # Before the search runs (Enter), nothing is known about the new text.
        return "" if search.pending else catalog.t("results.none")
    if search.showing_groups:
        return catalog.t(
            pair_key("search.found_files", search.total, search.total_hits),
            files=f"{search.total:,}",
            pages=f"{search.total_hits:,}",
        )
    return catalog.t(
        count_key("results.summary", search.total),
        total=f"{search.total:,}",
        seconds=f"{search.elapsed:.2f}",
    )
