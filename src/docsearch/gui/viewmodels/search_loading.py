"""Loading one page of a search for the view model (M11-T13). No Qt, no view state.

``load_page`` runs on the worker thread. A browse (a query with filters and no words) lists
files through ``browse_hits``; anything else runs ``search`` or ``search_files``. The first
page of a typed query asks the service once whether it is a browse (``is_browse``); later
pages of the same request do not ask again.
"""

from __future__ import annotations

from docsearch.common.errors import DocSearchError
from docsearch.gui.viewmodels.search_contract import PageOutcome, SearchBackend, SearchRequest
from docsearch.search.query import QueryError
from docsearch.services.search import FileSearchResult, SearchResult

ERROR_QUERY = "error.query"
ERROR_SEARCH = "error.search"


def load_page(
    service: SearchBackend,
    request: SearchRequest,
    page: int,
    page_size: int,
    *,
    first: bool,
) -> PageOutcome:
    """One page of ``request``. Errors become the catalog key of the outcome, never raised."""
    try:
        browse = request.browse or (first and _is_browse(service, request))
        result = _page_of(service, request, page, page_size, browse=browse)
    except QueryError:
        return PageOutcome(page=page, error=ERROR_QUERY)
    except DocSearchError:
        return PageOutcome(page=page, error=ERROR_SEARCH)
    return PageOutcome(page=page, result=result, browse=browse)


def _is_browse(service: SearchBackend, request: SearchRequest) -> bool:
    """True when a typed query is a browse (filters, no words). Opens no index."""
    return service.is_browse(request.text, filters=request.filters, period=request.options.period)


def _page_of(
    service: SearchBackend,
    request: SearchRequest,
    page: int,
    page_size: int,
    *,
    browse: bool,
) -> SearchResult | FileSearchResult:
    if browse:
        return service.browse_hits(
            request.text,
            filters=request.filters,
            period=request.options.period,
            sort=request.options.sort,
            page=page,
            page_size=page_size,
        )
    if request.grouped:
        return service.search_files(
            request.text,
            mode=request.mode,
            filters=request.filters,
            page=page,
            page_size=page_size,
            match=request.options.match,
            sort=request.options.sort,
            period=request.options.period,
        )
    return service.search(
        request.text,
        mode=request.mode,
        filters=request.filters,
        page=page,
        page_size=page_size,
        match=request.options.match,
        sort=request.options.sort,
        period=request.options.period,
    )
