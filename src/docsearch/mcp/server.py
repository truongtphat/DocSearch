"""The stdio loop and the process entry point of the MCP server (M12-T03).

stdout carries the protocol only. ``main`` points ``sys.stdout`` at stderr, so a stray print can
never corrupt the stream; logs go to the daily log file.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import date
from pathlib import Path
from typing import BinaryIO, Final

from docsearch.agent_tools import build_registry
from docsearch.common.errors import ConfigError
from docsearch.common.logging import close_logging, setup_logging
from docsearch.common.paths import config_path as default_config_path
from docsearch.common.paths import logs_dir
from docsearch.config.loader import load_settings, write_settings
from docsearch.mcp.framing import Oversize, read_messages, write_message
from docsearch.mcp.protocol import (
    INTERNAL_ERROR,
    INVALID_REQUEST,
    PARSE_ERROR,
    error,
    valid_id,
)
from docsearch.mcp.session import McpSession
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.contracts import ContractService
from docsearch.services.indexing import open_default_index
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService, default_index_exists

CONFIG_ERROR_EXIT: Final = 3  # the same as the CLI's ExitCode.CONFIG, so scripts see one code
OVERSIZE_TEXT: Final = "message too large"
PARSE_TEXT: Final = "parse error"
INTERNAL_TEXT: Final = "internal error"

_LOG = logging.getLogger("docsearch.mcp")


def serve(stdin: BinaryIO, stdout: BinaryIO, session: McpSession) -> None:
    """Read messages until end of file; write one reply for each message that has one."""
    for item in read_messages(stdin):
        reply = _reply_for(item, session)
        if reply is not None:
            write_message(stdout, reply)


def build_session(config_file: Path | None = None) -> McpSession:
    """The session over the real services, configured from the user's settings.

    ``config_file`` is the ``config.toml`` to read and write; ``None`` means the default file.
    """
    settings = load_settings(config_file)
    registry = build_registry(
        search=SearchService(settings),
        pages=PageTextService(),
        status=StatusService(),
        roots=settings.roots,
        invoices=InvoiceListService(
            open_default_index, today=date.today, index_exists=default_index_exists
        ),
        contracts=ContractService(open_default_index, index_exists=default_index_exists),
    )
    access = AgentAccessService(
        load=lambda: load_settings(config_file),
        save=lambda new: write_settings(new, config_file or default_config_path()),
    )
    return McpSession(registry, access)


def main(config_file: Path | None = None) -> int:
    """Run the server on the process's stdin and stdout. Returns the exit code."""
    setup_logging(logs_dir())
    protocol_out = sys.stdout.buffer
    sys.stdout = sys.stderr
    try:
        session = build_session(config_file)
    except ConfigError as exc:
        sys.stderr.write(f"DocSearch MCP server cannot start: {exc}\n")
        close_logging()
        return CONFIG_ERROR_EXIT
    try:
        serve(sys.stdin.buffer, protocol_out, session)
    finally:
        close_logging()
    return 0


def _reply_for(item: bytes | Oversize, session: McpSession) -> dict[str, object] | None:
    if isinstance(item, Oversize):
        return error(None, INVALID_REQUEST, OVERSIZE_TEXT)
    try:
        message: object = json.loads(item.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return error(None, PARSE_ERROR, PARSE_TEXT)
    try:
        return session.handle(message)
    except Exception as exc:  # last resort: one bad message must not end the server
        _LOG.error("mcp message failed: %s", type(exc).__name__)
        return _internal_error_reply(message)


def _internal_error_reply(message: object) -> dict[str, object] | None:
    """The -32603 reply for a message that failed. A notification gets no reply."""
    if not isinstance(message, dict):
        return error(None, INTERNAL_ERROR, INTERNAL_TEXT)
    if "id" not in message:
        return None
    request_id = message["id"] if valid_id(message["id"]) else None
    return error(request_id, INTERNAL_ERROR, INTERNAL_TEXT)
