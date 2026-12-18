"""Public repo hygiene (M0-T12, CLAUDE.md "Public repository").

Scans every file git would publish (tracked, plus untracked but not ignored).
Rules are plain functions so the self-test can run them on planted samples.
Matches are masked in failure output so the report does not leak data.
Allowlist: tests/fixtures/hygiene_allowlist.txt (entries need a decision).

Sample values that the scanner would flag are built at runtime from pieces.
"""

from __future__ import annotations

import fnmatch
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = ROOT / "tests" / "fixtures" / "hygiene_allowlist.txt"
MAX_FILE_BYTES = 1024 * 1024
BINARY_SNIFF_BYTES = 8192
TAX_WINDOW_CHARS = 20
MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)

RULE_OFFICE = "office-binary"
RULE_LARGE = "large-file"
RULE_EMAIL = "email"
RULE_PATH = "personal-path"
RULE_SECRET = "secret"
RULE_ENV = "env-file"
RULE_TAX = "tax-code"
RULE_REAL = "real-data-path"

DOCUMENT_SUFFIXES = frozenset(
    {
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".tif",
        ".tiff",
        ".jpg",
        ".jpeg",
        ".png",
        ".db",
        ".sqlite",
    }
)
ENV_SUFFIXES = frozenset({".pem", ".pfx", ".key"})
ENV_SETTINGS_PATH = ".claude/settings.local.json"
REAL_DATA_PREFIXES = ("real_data/", "reports/real/", "tests/.generated/")
ALLOWED_EMAIL_GLOBS = (
    "noreply@anthropic.com",
    "*@users.noreply.github.com",
    "*@example.com",
    "*@example.org",
)

# The lookbehind stops a match from starting mid-run; without it, long runs of
# word characters make the search quadratic.
EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PERSONAL_PATH_RE = re.compile(r"[A-Za-z]:\\Users\\(?!<|%|\{|Public\b)[^\\\s\"'`]+", re.IGNORECASE)
SECRET_RES = tuple(
    re.compile(p)
    for p in (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"AKIA[0-9A-Z]{16}",
        r"gh[pousr]_[A-Za-z0-9]{36,}",
        r"github_pat_[A-Za-z0-9_]{50,}",
        r"xox[baprs]-[A-Za-z0-9-]{10,}",
        r"sk-[A-Za-z0-9]{32,}",
        r"(?i)(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
    )
)
# Context words, then a 10-digit code with optional spaces/dashes (also covers 10 plain digits).
TAX_CONTEXT_RE = re.compile(r"\bMST\b|mã số thuế", re.IGNORECASE)
TAX_NUMBER_RE = re.compile(r"\b\d{4}[ -]?\d{3}[ -]?\d{3}\b")


@dataclass(frozen=True)
class Finding:
    """One rule hit. ``detail`` is already masked; ``line`` is 0 for whole-file hits."""

    rule: str
    path: str
    line: int
    detail: str

    def render(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{where}: {self.rule} \u2013 {self.detail}"


def mask(value: str) -> str:
    """Hide the middle of a matched value so failure output does not leak it."""
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:2]}***{value[-2:]}"


def _line_at(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _matches(pattern: re.Pattern[str], text: str) -> Iterator[tuple[int, str]]:
    for m in pattern.finditer(text):
        yield _line_at(text, m.start()), m.group(0)


def _findings(rule: str, pattern: re.Pattern[str], path: str, text: str) -> list[Finding]:
    return [Finding(rule, path, line, mask(value)) for line, value in _matches(pattern, text)]


# --- checksum for Vietnamese tax codes (MST) -------------------------------------------


def tax_check_digit(prefix9: str) -> int:
    """Check digit from the first nine digits: ``10 - (sum % 11)``; >9 means no valid code."""
    total = sum(int(d) * w for d, w in zip(prefix9, MST_WEIGHTS, strict=True))
    return 10 - total % 11


def is_valid_tax_code(digits: str) -> bool:
    if len(digits) != 10 or not (digits.isascii() and digits.isdigit()):
        return False
    check = tax_check_digit(digits[:9])
    return check <= 9 and check == int(digits[9])


# --- path rules -------------------------------------------------------------------------


def rule_office_binary(path: str) -> list[Finding]:
    if PurePosixPath(path).suffix.lower() in DOCUMENT_SUFFIXES:
        return [Finding(RULE_OFFICE, path, 0, "document or binary file type")]
    return []


def rule_large_file(path: str, size: int) -> list[Finding]:
    if size < MAX_FILE_BYTES:
        return []
    return [Finding(RULE_LARGE, path, 0, f"{size} bytes")]


def rule_env_file(path: str) -> list[Finding]:
    pure = PurePosixPath(path)
    sensitive = (
        pure.name == ".env"
        or pure.name.startswith(".env.")
        or pure.suffix.lower() in ENV_SUFFIXES
        or path == ENV_SETTINGS_PATH
    )
    return [Finding(RULE_ENV, path, 0, "secret-bearing file name")] if sensitive else []


def rule_real_data_path(path: str) -> list[Finding]:
    if path.startswith(REAL_DATA_PREFIXES):
        return [Finding(RULE_REAL, path, 0, "real-data location")]
    return []


# --- text rules -------------------------------------------------------------------------


def is_allowed_email(address: str) -> bool:
    lowered = address.lower()
    return any(fnmatch.fnmatchcase(lowered, glob) for glob in ALLOWED_EMAIL_GLOBS)


def rule_email(path: str, text: str) -> list[Finding]:
    return [
        Finding(RULE_EMAIL, path, line, mask(value))
        for line, value in _matches(EMAIL_RE, text)
        if not is_allowed_email(value)
    ]


def rule_personal_path(path: str, text: str) -> list[Finding]:
    return _findings(RULE_PATH, PERSONAL_PATH_RE, path, text)


def rule_secret(path: str, text: str) -> list[Finding]:
    return [f for pattern in SECRET_RES for f in _findings(RULE_SECRET, pattern, path, text)]


def rule_tax_code(path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for context in TAX_CONTEXT_RE.finditer(text):
        start = context.end()
        window = text[start : start + TAX_WINDOW_CHARS]
        for number in TAX_NUMBER_RE.finditer(window):
            digits = re.sub(r"[ -]", "", number.group(0))
            if is_valid_tax_code(digits):
                line = _line_at(text, start + number.start())
                findings.append(Finding(RULE_TAX, path, line, mask(digits)))
    return findings


def text_findings(path: str, text: str) -> list[Finding]:
    return [
        *rule_email(path, text),
        *rule_personal_path(path, text),
        *rule_secret(path, text),
        *rule_tax_code(path, text),
    ]


# --- scanning and allowlist -------------------------------------------------------------


def read_text_or_none(file: Path) -> str | None:
    """UTF-8 text, or None for files that look binary (NUL byte in the first 8 KB)."""
    data = file.read_bytes()
    if b"\x00" in data[:BINARY_SNIFF_BYTES]:
        return None
    return data.decode("utf-8", errors="replace")


def scan_file(rel: str, file: Path) -> list[Finding]:
    findings = [
        *rule_office_binary(rel),
        *rule_env_file(rel),
        *rule_real_data_path(rel),
        *rule_large_file(rel, file.stat().st_size),
    ]
    text = read_text_or_none(file)
    if text is not None:
        findings.extend(text_findings(rel, text))
    return findings


def list_repo_files() -> list[str]:
    """Tracked plus untracked-but-not-ignored files, skipping deleted paths and .venv/."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    names = result.stdout.decode("utf-8").split("\0")
    return [
        name for name in names if name and not name.startswith(".venv/") and (ROOT / name).is_file()
    ]


def load_allowlist(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        rule, sep, glob = line.partition(":")
        if not sep or not rule.strip() or not glob.strip():
            raise ValueError(f"malformed allowlist line: {line!r}")
        entries.append((rule.strip(), glob.strip()))
    return entries


def is_allowlisted(finding: Finding, allow: list[tuple[str, str]]) -> bool:
    return any(
        finding.rule == rule and fnmatch.fnmatchcase(finding.path, glob) for rule, glob in allow
    )


@pytest.fixture(scope="session")
def repo_findings() -> list[Finding]:
    allow = load_allowlist(ALLOWLIST_PATH)
    found = [f for rel in list_repo_files() for f in scan_file(rel, ROOT / rel)]
    return [f for f in found if not is_allowlisted(f, allow)]


def _assert_no_findings(findings: list[Finding], rule: str) -> None:
    hits = [f.render() for f in findings if f.rule == rule]
    assert not hits, "\n".join(hits)


# --- repository rules (one test per rule) -----------------------------------------------


def test_no_office_or_binary_documents(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_OFFICE)


def test_no_large_files(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_LARGE)


def test_no_email_addresses(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_EMAIL)


def test_no_personal_windows_paths(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_PATH)


def test_no_secrets(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_SECRET)


def test_no_env_files(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_ENV)


def test_no_valid_vietnamese_tax_codes(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_TAX)


def test_no_real_data_paths(repo_findings: list[Finding]) -> None:
    _assert_no_findings(repo_findings, RULE_REAL)


# --- self-test: the rules are proven on planted samples, built at runtime ---------------


def _valid_tax_code() -> str:
    prefix = "123456789"
    return prefix + str(tax_check_digit(prefix))


def _failing_tax_code() -> str:
    prefix = "123456789"
    return prefix + str((tax_check_digit(prefix) + 1) % 10)


def _planted_cases() -> list[tuple[str, str, str]]:
    """(relative name, content, rule that must fire)."""
    email = "someone" + "@" + "gmail.com"
    user_path = "C:" + "\\Users\\" + "alice" + "\\Desktop\\a.txt"
    token = "gh" + "p_" + "Ab3" * 12
    return [
        ("contact.txt", f"contact: {email}\n", RULE_EMAIL),
        ("paths.txt", f"open {user_path}\n", RULE_PATH),
        ("token.txt", f"{token}\n", RULE_SECRET),
        ("cfg.txt", 'password = "' + "Qw9x" * 3 + '"\n', RULE_SECRET),
        (".env", "X=1\n", RULE_ENV),
        ("tax.txt", f"MST {_valid_tax_code()}\n", RULE_TAX),
        ("scan.pdf", "", RULE_OFFICE),
        ("real_data/x.txt", "x\n", RULE_REAL),
        ("tests/.generated/g.txt", "x\n", RULE_REAL),
        ("big.txt", "a" * MAX_FILE_BYTES, RULE_LARGE),
    ]


def _allowed_cases() -> list[tuple[str, str]]:
    """(relative name, content) that must produce no finding at all."""
    return [
        ("ok_noreply.txt", "contact: noreply@anthropic.com\n"),
        ("ok_github.txt", "user@users.noreply.github.com\n"),
        ("ok_example.txt", "sample: user@example.com\n"),
        ("ok_placeholder.txt", "C:" + "\\Users\\<name>\\Documents\n"),
        ("ok_env_placeholder.txt", "C:" + "\\Users\\%USERNAME%\\x\n"),
        ("ok_bad_mst.txt", f"MST {_failing_tax_code()}\n"),
        ("ok_digits_no_context.txt", f"code {_valid_tax_code()}\n"),
    ]


def _write_sample(root: Path, name: str, content: str) -> Path:
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")
    return file


@pytest.mark.parametrize(
    ("name", "content", "rule"),
    _planted_cases(),
    ids=[case[0] for case in _planted_cases()],
)
def test_rules_detect_planted_violations(
    tmp_path: Path, name: str, content: str, rule: str
) -> None:
    file = _write_sample(tmp_path, name, content)
    rules_hit = {f.rule for f in scan_file(name, file)}
    assert rule in rules_hit


@pytest.mark.parametrize(
    ("name", "content"),
    _allowed_cases(),
    ids=[case[0] for case in _allowed_cases()],
)
def test_allowed_cases_pass(tmp_path: Path, name: str, content: str) -> None:
    file = _write_sample(tmp_path, name, content)
    hits = [f.render() for f in scan_file(name, file)]
    assert hits == []


def test_tax_checksum_rule_matches_formula() -> None:
    assert tax_check_digit("123456789") == 3
    assert is_valid_tax_code(_valid_tax_code())
    assert not is_valid_tax_code(_failing_tax_code())


def test_findings_mask_the_matched_value() -> None:
    email = "someone" + "@" + "gmail.com"
    findings = rule_email("contact.txt", f"contact: {email}\n")
    assert findings
    assert email not in findings[0].render()


def test_allowlist_suppresses_only_the_listed_rule(tmp_path: Path) -> None:
    allowlist_file = tmp_path / "allow.txt"
    allowlist_file.write_text("# header\n\noffice-binary:docs/*.pdf\n", encoding="utf-8")
    allow = load_allowlist(allowlist_file)
    listed = Finding(RULE_OFFICE, "docs/a.pdf", 0, "x")
    other_rule = Finding(RULE_LARGE, "docs/a.pdf", 0, "x")
    other_path = Finding(RULE_OFFICE, "src/a.pdf", 0, "x")
    assert is_allowlisted(listed, allow)
    assert not is_allowlisted(other_rule, allow)
    assert not is_allowlisted(other_path, allow)


# Every allowlist entry needs a decision in docs/decisions.md; list each one here with its id.
APPROVED_ALLOWLIST = [
    ("office-binary", "docs/img/gui/*.png"),  # D-055: synthetic GUI screenshots
    ("office-binary", "src/docsearch/gui/resources/icons/*.png"),  # D-096: app icon pictures
    ("office-binary", "build/assets/*.png"),  # D-096: installer icon picture
    ("office-binary", "src/docsearch/gui/resources/fonts/*.ttf"),  # D-103: bundled fonts, OFL-1.1
]


def test_repo_allowlist_has_only_approved_entries() -> None:
    assert load_allowlist(ALLOWLIST_PATH) == APPROVED_ALLOWLIST
