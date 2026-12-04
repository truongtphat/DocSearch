"""Composition root: builds the services that interfaces use, from ``Settings``.

Later tasks add services as fields and construct them in :func:`build_container`. Interfaces
receive a ``Container`` and never construct infrastructure themselves.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.config.settings import Settings
from docsearch.platform.opener import default_opener
from docsearch.scanning.walker import Walker
from docsearch.services.indexing import IndexingService
from docsearch.services.opening import OpenService
from docsearch.services.search import SearchService
from docsearch.services.survey import SurveyService


@dataclass(frozen=True, slots=True)
class Container:
    """Everything a command needs. Frozen: build a new container instead of mutating one."""

    settings: Settings
    survey: SurveyService
    indexing: IndexingService
    search: SearchService
    opening: OpenService


def build_container(settings: Settings) -> Container:
    """Create the container for the given settings. Does no I/O (the index opens per run)."""
    survey = SurveyService(settings, Walker.from_settings(settings))
    indexing = IndexingService(settings)
    search = SearchService(settings)
    opening = OpenService(opener=default_opener())
    return Container(
        settings=settings,
        survey=survey,
        indexing=indexing,
        search=search,
        opening=opening,
    )
