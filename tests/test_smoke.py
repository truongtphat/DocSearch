import re

import docsearch


def test_package_imports_and_has_version() -> None:
    # The value changes with every feature or fix (D-091); tests/test_version_sync.py checks
    # that the three version places agree.
    assert re.fullmatch(r"\d+\.\d+\.\d+", docsearch.__version__)
