"""Errors of the search package. Moved here from ``search/query.py`` (M11-T02).

``search/query.py`` and ``search/periods.py`` both raise :class:`QueryError`; it lives in its own
module so that neither imports the other for it.
"""

from __future__ import annotations

from docsearch.common.errors import DocSearchError


class QueryError(DocSearchError):
    """The search text or a filter value is not valid."""
