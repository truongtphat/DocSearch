"""7z and RAR readers through the bundled 7-Zip console program (M9-T07, D-073).

Listing runs first (``7z l -slt``) and ``check_members`` sees every member before anything is
written. Extraction then runs ``7z x`` into ``dest``, which is always the new partial folder made
by ``writer.extract_atomically``. ``-y`` is therefore safe: the folder is new, and duplicate
names were refused by ``check_members``. ``-ao`` (overwrite switches) is never passed.

Messages carry the reason and the exit code only. 7-Zip's output can contain document names,
so it is never copied into an error message or a log line.
"""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Callable, Iterator
from pathlib import Path

from docsearch.archives.safety import check_members
from docsearch.archives.sevenzip_tool import (
    LIST_TIMEOUT,
    Runner,
    RunResult,
    extract_timeout,
    run_hidden,
)
from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveTooLargeError,
    ArchiveToolMissingError,
    ArchiveUnsafePathError,
)
from docsearch.common.fs import to_os_path
from docsearch.domain.archives import ArchiveLimits, ArchiveMember
from docsearch.domain.enums import ArchiveKind

SEVEN_ZIP_MAGIC = b"7z\xbc\xaf\x27\x1c"
RAR4_MAGIC = b"Rar!\x1a\x07\x00"
RAR5_MAGIC = b"Rar!\x1a\x07\x01\x00"
_MAGICS: dict[ArchiveKind, tuple[bytes, ...]] = {
    ArchiveKind.SEVEN_ZIP: (SEVEN_ZIP_MAGIC,),
    ArchiveKind.RAR: (RAR4_MAGIC, RAR5_MAGIC),
}
_EXTENSIONS: dict[ArchiveKind, frozenset[str]] = {
    ArchiveKind.SEVEN_ZIP: frozenset({".7z"}),
    ArchiveKind.RAR: frozenset({".rar"}),
}
# Matched against stderr only: a listing of an unencrypted archive prints "Encrypted = -" for
# every member, so stdout must never decide this.
_ENCRYPTED_MARKERS = (
    "wrong password",
    "can not open encrypted archive",
    "data error in encrypted file",
)
_CORRUPT_MARKERS = (
    "can not open the file as archive",
    "unexpected end",
    "data error",
    "crc failed",
)
EXIT_WARNING = 1
_UNIX_MODE_LENGTH = 10
# A fixed dummy password. Unencrypted archives ignore it; encrypted ones fail with "Wrong password"
# instead of prompting (stdin is closed as well). A bare "-p" would make 7-Zip prompt.
_DUMMY_PASS_SWITCH = "-pdocsearch-no-password"
_UTF8_CONSOLE = "-sccUTF-8"


def _raise_for_result(result: RunResult, path: Path, *, allow_warning: bool) -> None:
    """Map a failed run to an archive error. Exit code 0 passes. Exit code 1 (warning) passes
    only when ``allow_warning`` is set (listing) and the output reports no damage. Extraction
    never accepts a warning: a skipped file must not be recorded as a finished folder."""
    if result.returncode == 0:
        return
    if any(marker in result.stderr.casefold() for marker in _ENCRYPTED_MARKERS):
        raise ArchiveEncryptedError("archive is password protected", path=path)
    text = f"{result.stdout}\n{result.stderr}".casefold()
    damaged = any(marker in text for marker in _CORRUPT_MARKERS)
    if not (allow_warning and result.returncode == EXIT_WARNING) or damaged:
        raise ArchiveCorruptError(
            f"7-Zip could not read the archive (exit code {result.returncode})", path=path
        )


def _blocks(text: str) -> Iterator[dict[str, str]]:
    """Split ``-slt`` output into blocks of ``Key = Value`` lines, separated by blank lines."""
    block: dict[str, str] = {}
    for raw_line in text.split("\n"):
        line = raw_line.rstrip("\r")
        if not line.strip():
            if block:
                yield block
                block = {}
            continue
        key, separator, rest = line.partition("=")
        if not separator:
            raise ArchiveCorruptError("7-Zip listing is not understood")
        block[key.strip()] = rest.removeprefix(" ")
    if block:
        yield block


def _number(value: str | None) -> int:
    return int(value) if value and value.isdigit() else 0


def _is_unix_mode(token: str, kind: str) -> bool:
    return len(token) == _UNIX_MODE_LENGTH and token[:1] == kind


def _member(fields: dict[str, str]) -> ArchiveMember:
    attributes = fields.get("Attributes", "").split()
    first = attributes[0] if attributes else ""
    is_dir = fields.get("Folder") == "+" or "D" in first or _is_unix_mode(first, "d")
    is_link = any(_is_unix_mode(token, "l") for token in attributes)
    return ArchiveMember(
        name=unicodedata.normalize("NFC", fields["Path"]),
        size=_number(fields.get("Size")),
        packed_size=_number(fields.get("Packed Size")),
        is_dir=is_dir,
        is_link=is_link,
        encrypted=fields.get("Encrypted") == "+",
    )


def _members_of(text: str, archive_arg: str) -> Iterator[ArchiveMember]:
    """Members of a listing. Archive-level blocks (with ``Type`` or the archive's own path)
    are skipped; a member block without a path is refused."""
    for fields in _blocks(text):
        if "Type" in fields or fields.get("Path") == archive_arg:
            continue
        if "Path" not in fields:
            raise ArchiveCorruptError("7-Zip listing is not understood")
        yield _member(fields)


def _verify_tree(dest: Path, limits: ArchiveLimits) -> int:
    """Walk the extracted folder: refuse links and junctions, count files and their bytes."""
    files = 0
    total = 0
    pending = [to_os_path(dest)]
    while pending:
        folder = pending.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.is_symlink() or os.path.isjunction(entry.path):
                    raise ArchiveUnsafePathError("extracted files contain a link")
                if entry.is_dir(follow_symlinks=False):
                    pending.append(entry.path)
                    continue
                if not entry.is_file(follow_symlinks=False):
                    raise ArchiveUnsafePathError("extracted files contain a special entry")
                files += 1
                total += entry.stat(follow_symlinks=False).st_size
                if total > limits.max_total_bytes:
                    raise ArchiveTooLargeError("archive holds more uncompressed data than allowed")
    return files


class SevenZipReader:
    """Reads ``.7z`` or ``.rar`` archives through 7-Zip. One instance per format."""

    def __init__(
        self,
        kind: ArchiveKind,
        locate: Callable[[], Path | None],
        runner: Runner = run_hidden,
    ) -> None:
        self._kind = kind
        self._locate = locate
        self._runner = runner

    @property
    def kind(self) -> ArchiveKind:
        """The format this reader handles (7z or RAR)."""
        return self._kind

    @property
    def extensions(self) -> frozenset[str]:
        """``{".7z"}`` or ``{".rar"}``."""
        return _EXTENSIONS[self._kind]

    def detect(self, path: Path, head: bytes) -> bool:
        """True when the first bytes are this format's signature. No tool is needed."""
        return any(head.startswith(magic) for magic in _MAGICS[self._kind])

    def _program(self) -> str:
        exe = self._locate()
        if exe is None:
            raise ArchiveToolMissingError(
                f"{self._kind.value} archives need the 7-Zip program, which is not installed"
            )
        return str(exe)

    def _run(
        self, argv: list[str], timeout: float, path: Path, *, allow_warning: bool
    ) -> RunResult:
        result = self._runner(argv, timeout)
        _raise_for_result(result, path, allow_warning=allow_warning)
        return result

    def _listing(self, exe: str, path: Path) -> Iterator[ArchiveMember]:
        archive_arg = to_os_path(path)
        argv = [exe, "l", "-slt", "-ba", _DUMMY_PASS_SWITCH, _UTF8_CONSOLE, archive_arg]
        result = self._run(argv, LIST_TIMEOUT, path, allow_warning=True)
        yield from _members_of(result.stdout, archive_arg)

    def list_members(self, path: Path) -> Iterator[ArchiveMember]:
        """Yield every member of the archive; nothing is extracted."""
        yield from self._listing(self._program(), path)

    def extract(self, path: Path, dest: Path, limits: ArchiveLimits) -> int:
        """Check the listing, extract into the new folder ``dest`` and return the file count.

        ``dest`` must be the empty partial folder from ``extract_atomically``. Any failure
        after the first write leaves the files in ``dest`` for the caller to remove.
        """
        exe = self._program()
        archive_arg = to_os_path(path)
        size = Path(archive_arg).stat().st_size
        check_members(self._listing(exe, path), size, limits)
        argv = [
            exe,
            "x",
            archive_arg,
            f"-o{to_os_path(dest)}",
            "-y",
            "-bso0",
            "-bsp0",
            _DUMMY_PASS_SWITCH,
            _UTF8_CONSOLE,
        ]
        self._run(argv, extract_timeout(size), path, allow_warning=False)
        return _verify_tree(dest, limits)
