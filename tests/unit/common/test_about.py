"""About facts of the footer (M12-T13, D-092): version, author and the repository address."""

from __future__ import annotations

import docsearch
from docsearch.common.about import AUTHOR, REPO_URL, app_version


def test_app_version_is_the_package_version() -> None:
    assert app_version() == docsearch.__version__


def test_repo_url_is_the_github_repository() -> None:
    assert REPO_URL.startswith("https://github.com/")
    assert REPO_URL.endswith("/DocSearch")


def test_author_is_named() -> None:
    assert AUTHOR.strip() != ""
