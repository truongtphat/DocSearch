"""7z and RAR reader through a fake 7-Zip runner, plus real-tool tests (M9-T07, D-073).

The fake runner returns canned ``RunResult``s and records every argument list. The ``sevenzip``
tests run the real 7-Zip program when ``find_7z`` finds one and skip otherwise.
"""

from __future__ import annotations

import os
import subprocess
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from docsearch.archives import builtin_archive_readers, extract_atomically
from docsearch.archives.sevenzip_reader import SevenZipReader
from docsearch.archives.sevenzip_tool import RunResult, extract_timeout, find_7z
from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveTooLargeError,
    ArchiveToolMissingError,
    ArchiveUnsafePathError,
)
from docsearch.common.hashing import hash_file
from docsearch.common.paths import resource_dir
from docsearch.domain.archives import ArchiveLimits, ArchiveMember
from docsearch.domain.enums import ArchiveKind
from docsearch_testkit.rar5 import (
    BLOCK_END,
    BLOCK_FILE,
    BLOCK_MAIN,
    RAR5_SIGNATURE,
    parse_rar5_blocks,
    vint,
    write_rar5_stored,
)

SEVEN_ZIP_SIGNATURE = b"7z\xbc\xaf\x27\x1c"
RAR4_SIGNATURE = b"Rar!\x1a\x07\x00"
SEVENZIP_PROGRAM = find_7z(resource_dir(), os.environ)
NO_7Z = pytest.mark.skipif(SEVENZIP_PROGRAM is None, reason="7-Zip not found")
UNLIMITED = ArchiveLimits()
VIETNAMESE_FOLDER = "Hợp đồng mẫu"
VIETNAMESE_NOTE = "Hợp đồng mẫu/ghi chú.txt"
OK = RunResult(returncode=0, stdout="", stderr="")


def _block(fields: dict[str, str]) -> str:
    return "\n".join(f"{key} = {value}" for key, value in fields.items())


def _listing(archive: Path) -> str:
    """A 3-member listing: a folder, a file with a Vietnamese name, a plain file."""
    blocks = [
        _block({"Path": str(archive), "Type": "7z", "Physical Size": "300"}),
        _block(
            {
                "Path": VIETNAMESE_FOLDER,
                "Size": "",
                "Packed Size": "0",
                "Attributes": "D ....",
                "Folder": "+",
                "Encrypted": "-",
            }
        ),
        _block(
            {
                "Path": VIETNAMESE_NOTE,
                "Size": "12",
                "Packed Size": "14",
                "Attributes": "A ....A",
                "Encrypted": "-",
            }
        ),
        _block({"Path": "plain.txt", "Size": "5", "Packed Size": "7", "Attributes": "A ....A"}),
    ]
    return "\n\n".join(blocks) + "\n"


def _single(path: str, *, size: int = 5, attributes: str = "A ....A", extra: str = "") -> str:
    text = _block({"Path": path, "Size": str(size), "Packed Size": "7", "Attributes": attributes})
    return text + (f"\n{extra}" if extra else "") + "\n"


@dataclass
class FakeRunner:
    """Answers list and extract calls with canned results; records every call."""

    listing: RunResult = OK
    extraction: RunResult = OK
    listing_text: str = ""
    on_extract: Callable[[Path], None] | None = None
    calls: list[tuple[list[str], float]] = field(default_factory=list)

    def __call__(self, argv: list[str] | tuple[str, ...], timeout: float) -> RunResult:
        argv_list = list(argv)
        self.calls.append((argv_list, timeout))
        if argv_list[1] == "l":
            return RunResult(self.listing.returncode, self.listing_text, self.listing.stderr)
        dest = Path(next(arg[2:] for arg in argv_list if arg.startswith("-o")))
        if self.on_extract is not None and self.extraction.returncode == 0:
            self.on_extract(dest)
        return self.extraction


def _reader(runner: FakeRunner, kind: ArchiveKind = ArchiveKind.SEVEN_ZIP) -> SevenZipReader:
    return SevenZipReader(kind, lambda: Path("C:/tools/7z.exe"), runner=runner)


def _archive(tmp_path: Path, name: str = "sample.7z") -> Path:
    path = tmp_path / name
    path.write_bytes(SEVEN_ZIP_SIGNATURE + b"\x00" * 32)
    return path


def test_detect_checks_the_signature_of_each_format_only() -> None:
    seven = _reader(FakeRunner())
    rar = _reader(FakeRunner(), ArchiveKind.RAR)

    assert seven.detect(Path("a.7z"), SEVEN_ZIP_SIGNATURE)
    assert not seven.detect(Path("a.7z"), RAR4_SIGNATURE)
    assert rar.detect(Path("a.rar"), RAR4_SIGNATURE)
    assert rar.detect(Path("a.rar"), RAR5_SIGNATURE)
    assert not rar.detect(Path("a.rar"), SEVEN_ZIP_SIGNATURE)
    assert seven.extensions == frozenset({".7z"})
    assert rar.extensions == frozenset({".rar"})


def test_builtin_registry_holds_zip_then_7z_then_rar(tmp_path: Path) -> None:
    registry = builtin_archive_readers(lambda: None)
    kinds = [reader.kind for reader in registry.readers()]

    assert kinds == [ArchiveKind.ZIP, ArchiveKind.SEVEN_ZIP, ArchiveKind.RAR]
    rar_file = tmp_path / "pack.rar"
    rar_file.write_bytes(RAR5_SIGNATURE + b"\x00" * 8)
    chosen = registry.for_file(rar_file, rar_file.read_bytes()[:16])
    assert chosen is not None
    assert chosen.kind is ArchiveKind.RAR


def test_listing_parses_folders_files_and_vietnamese_names(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(listing_text=_listing(archive))

    members = list(_reader(runner).list_members(archive))

    assert [m.name for m in members] == [VIETNAMESE_FOLDER, VIETNAMESE_NOTE, "plain.txt"]
    assert members[0].is_dir and not members[0].is_link
    assert members[1] == ArchiveMember(
        name=VIETNAMESE_NOTE, size=12, packed_size=14, is_dir=False, is_link=False, encrypted=False
    )
    assert members[2].size == 5
    assert not any(m.encrypted for m in members)


def test_listing_normalises_names_to_nfc(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    decomposed = unicodedata.normalize("NFD", "Hợp đồng.txt")
    runner = FakeRunner(listing_text=_single(decomposed))

    (member,) = list(_reader(runner).list_members(archive))

    assert member.name == unicodedata.normalize("NFC", "Hợp đồng.txt")


def test_listing_runs_with_empty_password_utf8_and_no_extraction(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(listing_text=_listing(archive))

    list(_reader(runner).list_members(archive))

    (argv, _timeout) = runner.calls[0]
    assert argv == [
        str(Path("C:/tools/7z.exe")),
        "l",
        "-slt",
        "-ba",
        "-pdocsearch-no-password",
        "-sccUTF-8",
        str(archive),
    ]


def test_listing_skips_the_archive_header_block_without_a_type(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    text = _single(str(archive)) + "\n" + _single("kept.txt")
    runner = FakeRunner(listing_text=text)

    names = [m.name for m in _reader(runner).list_members(archive)]

    assert names == ["kept.txt"]


def test_link_attribute_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(listing_text=_single("evil-link", attributes="A lrwxrwxrwx"))

    with pytest.raises(ArchiveUnsafePathError):
        _reader(runner).extract(archive, tmp_path / "out", UNLIMITED)

    assert [argv[1] for argv, _ in runner.calls] == ["l"]


def test_encrypted_member_is_refused_before_extraction(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(listing_text=_single("secret.txt", extra="Encrypted = +"))

    with pytest.raises(ArchiveEncryptedError):
        _reader(runner).extract(archive, tmp_path / "out", UNLIMITED)

    assert [argv[1] for argv, _ in runner.calls] == ["l"]


@pytest.mark.parametrize(
    ("returncode", "stderr", "expected"),
    [
        (2, "Can not open the file as archive", ArchiveCorruptError),
        (2, "Unexpected end of archive", ArchiveCorruptError),
        (2, "Data Error in encrypted file", ArchiveEncryptedError),
        (2, "Wrong password", ArchiveEncryptedError),
        (2, "Can not open encrypted archive. Wrong password?", ArchiveEncryptedError),
        (7, "Command line error", ArchiveCorruptError),
    ],
)
def test_listing_failures_map_to_archive_errors(
    tmp_path: Path, returncode: int, stderr: str, expected: type[Exception]
) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(listing=RunResult(returncode, "", stderr))

    with pytest.raises(expected):
        list(_reader(runner).list_members(archive))


def test_extract_refuses_a_warning_exit_code(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    dest = tmp_path / "partial"
    dest.mkdir()
    runner = FakeRunner(
        listing_text=_single("a.txt"),
        extraction=RunResult(1, "", "WARNING: a file was skipped"),
    )

    with pytest.raises(ArchiveCorruptError):
        _reader(runner).extract(archive, dest, UNLIMITED)


def test_encrypted_marker_in_stdout_alone_is_not_password_protection(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    partial_listing = _single("a.txt", extra="Encrypted = -")
    runner = FakeRunner(
        listing=RunResult(2, partial_listing, "Can not open the file as archive"),
    )

    with pytest.raises(ArchiveCorruptError) as caught:
        list(_reader(runner).list_members(archive))

    assert not isinstance(caught.value, ArchiveEncryptedError)


def test_a_warning_exit_code_alone_is_not_an_error(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner(
        listing=RunResult(1, "", "WARNING: something minor"), listing_text=_single("a.txt")
    )

    names = [m.name for m in _reader(runner).list_members(archive)]

    assert names == ["a.txt"]


def test_error_messages_carry_the_exit_code_not_the_member_names(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    secret_name = "Hợp đồng bí mật.docx"
    runner = FakeRunner(listing=RunResult(2, "", f"Can not open the file as archive {secret_name}"))

    with pytest.raises(ArchiveCorruptError) as caught:
        list(_reader(runner).list_members(archive))

    assert "exit code 2" in str(caught.value)
    assert secret_name not in str(caught.value)


def test_missing_tool_is_reported_before_any_run(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    runner = FakeRunner()
    reader = SevenZipReader(ArchiveKind.SEVEN_ZIP, lambda: None, runner=runner)

    with pytest.raises(ArchiveToolMissingError):
        list(reader.list_members(archive))
    with pytest.raises(ArchiveToolMissingError):
        reader.extract(archive, tmp_path / "out", UNLIMITED)

    assert runner.calls == []


def test_extract_argv_targets_dest_with_empty_password_and_never_overwrites(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    dest = tmp_path / "partial"
    dest.mkdir()
    runner = FakeRunner(listing_text=_single("a.txt", size=3))

    _reader(runner).extract(archive, dest, UNLIMITED)

    (list_argv, _), (extract_argv, timeout) = runner.calls
    assert extract_argv[1] == "x"
    assert f"-o{dest}" in extract_argv
    assert "-y" in extract_argv and "-sccUTF-8" in extract_argv
    assert "-pdocsearch-no-password" in extract_argv
    assert "-p" not in extract_argv  # a bare -p would make 7-Zip prompt
    assert not [arg for arg in extract_argv if arg.startswith("-ao")]
    assert list_argv[1] == "l"
    assert timeout == extract_timeout(archive.stat().st_size)


def test_extract_counts_the_files_written_and_refuses_a_run_that_exceeds_the_limit(
    tmp_path: Path,
) -> None:
    archive = _archive(tmp_path)
    dest = tmp_path / "partial"
    dest.mkdir()

    def write_files(folder: Path) -> None:
        (folder / "Hợp đồng").mkdir()
        (folder / "Hợp đồng" / "a.txt").write_bytes(b"12345")
        (folder / "b.txt").write_bytes(b"678")

    runner = FakeRunner(listing_text=_single("a.txt", size=3), on_extract=write_files)
    assert _reader(runner).extract(archive, dest, UNLIMITED) == 2

    second = tmp_path / "second"
    second.mkdir()
    over = FakeRunner(listing_text=_single("a.txt", size=3), on_extract=write_files)
    with pytest.raises(ArchiveTooLargeError):
        _reader(over).extract(archive, second, ArchiveLimits(max_total_bytes=6))


def test_a_junction_in_the_extracted_tree_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = _archive(tmp_path)
    dest = tmp_path / "partial"
    dest.mkdir()
    (dest / "f.txt").write_bytes(b"x")
    real_isjunction = os.path.isjunction

    def junction_for_f(path: str) -> bool:
        return path.endswith("f.txt") or real_isjunction(path)

    monkeypatch.setattr(os.path, "isjunction", junction_for_f)
    runner = FakeRunner(listing_text=_single("a.txt"))

    with pytest.raises(ArchiveUnsafePathError):
        _reader(runner).extract(archive, dest, UNLIMITED)


def test_a_real_timeout_from_the_runner_propagates(tmp_path: Path) -> None:
    archive = _archive(tmp_path)

    def expired(argv: list[str] | tuple[str, ...], timeout: float) -> RunResult:
        raise subprocess.TimeoutExpired(cmd=list(argv), timeout=timeout)

    reader = SevenZipReader(ArchiveKind.SEVEN_ZIP, lambda: Path("7z.exe"), runner=expired)

    with pytest.raises(subprocess.TimeoutExpired):
        list(reader.list_members(archive))


# --- RAR 5.0 fixture (stdlib writer) -------------------------------------------------------


def test_vint_uses_seven_bits_per_byte_least_significant_first() -> None:
    assert vint(0) == b"\x00"
    assert vint(127) == b"\x7f"
    assert vint(128) == b"\x80\x01"
    assert vint(300) == b"\xac\x02"


def test_rar5_fixture_has_main_file_and_end_blocks_with_valid_crcs(tmp_path: Path) -> None:
    payload = "Hợp đồng nội bộ\n".encode()
    rar = write_rar5_stored(tmp_path / "pack.rar", {"Hợp đồng/ghi chú.txt": payload, "b.txt": b"B"})

    blocks = parse_rar5_blocks(rar.read_bytes())

    assert [block.block_type for block in blocks] == [BLOCK_MAIN, BLOCK_FILE, BLOCK_FILE, BLOCK_END]
    assert blocks[1].data_size == len(payload)
    assert blocks[1].body.endswith("Hợp đồng/ghi chú.txt".encode())
    assert rar.read_bytes().startswith(RAR5_SIGNATURE)
    assert payload in rar.read_bytes()


def test_rar5_fixture_parser_refuses_a_damaged_header(tmp_path: Path) -> None:
    raw = bytearray(write_rar5_stored(tmp_path / "pack.rar", {"a.txt": b"abc"}).read_bytes())
    raw[len(RAR5_SIGNATURE) + 6] ^= 0xFF

    with pytest.raises(ValueError):
        parse_rar5_blocks(bytes(raw))


# --- real 7-Zip program (marker sevenzip) --------------------------------------------------


def _make_7z(source: Path, archive: Path) -> Path:
    assert SEVENZIP_PROGRAM is not None
    argv = [str(SEVENZIP_PROGRAM), "a", "-t7z", "-sccUTF-8", str(archive), *SEVEN_ZIP_INPUTS]
    subprocess.run(argv, cwd=source, stdin=subprocess.DEVNULL, capture_output=True, check=True)
    return archive


SEVEN_ZIP_INPUTS = ("Hợp đồng mẫu.txt", VIETNAMESE_FOLDER)
EXPECTED_FILES = {"Hợp đồng mẫu.txt", f"{VIETNAMESE_FOLDER}/ghi chú.txt"}


def _populate(source: Path) -> None:
    (source / VIETNAMESE_FOLDER).mkdir(parents=True)
    (source / "Hợp đồng mẫu.txt").write_text("Điều khoản mẫu\n", encoding="utf-8")
    (source / VIETNAMESE_FOLDER / "ghi chú.txt").write_text("Ghi chú giả định\n", encoding="utf-8")


def _relative_files(folder: Path) -> set[str]:
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}


def _round_trip(reader: SevenZipReader, archive: Path, target: Path) -> None:
    before = hash_file(archive)
    names = {member.name.replace("\\", "/") for member in reader.list_members(archive)}
    assert names >= EXPECTED_FILES
    count = extract_atomically(target, lambda partial: reader.extract(archive, partial, UNLIMITED))
    assert count == len(EXPECTED_FILES)
    assert _relative_files(target) == EXPECTED_FILES
    assert (target / "Hợp đồng mẫu.txt").read_text(encoding="utf-8") == "Điều khoản mẫu\n"
    assert hash_file(archive) == before
    assert not any(target.parent.glob(".~docsearch-*"))


@pytest.mark.sevenzip
@NO_7Z
def test_real_7z_archive_lists_and_extracts_through_the_reader(tmp_path: Path) -> None:
    source = tmp_path / "source"
    _populate(source)
    archive = tmp_path / "contracts.7z"
    _make_7z(source, archive)
    reader = SevenZipReader(ArchiveKind.SEVEN_ZIP, lambda: SEVENZIP_PROGRAM)

    _round_trip(reader, archive, tmp_path / "Contracts")


@pytest.mark.sevenzip
@NO_7Z
def test_real_rar5_fixture_lists_and_extracts_through_the_reader(tmp_path: Path) -> None:
    archive = write_rar5_stored(
        tmp_path / "contracts.rar",
        {
            "Hợp đồng mẫu.txt": "Điều khoản mẫu\n".encode(),
            f"{VIETNAMESE_FOLDER}/ghi chú.txt": "Ghi chú giả định\n".encode(),
        },
    )
    reader = SevenZipReader(ArchiveKind.RAR, lambda: SEVENZIP_PROGRAM)

    _round_trip(reader, archive, tmp_path / "Contracts")
