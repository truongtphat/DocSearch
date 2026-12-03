import docsearch


def test_package_imports_and_has_version() -> None:
    assert docsearch.__version__ == "0.1.0"
