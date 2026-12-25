"""The agent documentation names every tool, access level and ``mcp`` command (M12-T10).

The pages are plain text; the checks read the names from the code, so a new tool, access level or
command that is not documented fails the build:

- every tool of ``build_registry`` appears, as a code span, in ``docs/agent-tools.md`` and in the
  English user guide;
- every ``AgentAccess`` value appears as a code span in the same two pages;
- every ``docsearch mcp`` subcommand (from the Typer app) appears as ``mcp <name>`` in the English
  and Vietnamese user guides and in ``docs/agent-tools.md``;
- the cloud and text warnings appear verbatim in the English guide, and the Vietnamese warnings of
  ``vi.toml`` appear verbatim in the Vietnamese guide;
- the agent command pages and the public pages point to the MCP guide.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Final, cast

import click
import typer.main

from docsearch.agent_tools import build_registry
from docsearch.cli.app import app
from docsearch.domain.agent import CLOUD_WARNING, TEXT_WARNING, AgentAccess
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService

REPO: Final = Path(__file__).resolve().parents[1]
AGENT_TOOLS: Final = REPO / "docs" / "agent-tools.md"
USER_GUIDE: Final = REPO / "docs" / "user-guide.md"
USER_GUIDE_VI: Final = REPO / "docs" / "user-guide.vi.md"
VI_TOML: Final = REPO / "src" / "docsearch" / "gui" / "i18n" / "vi.toml"
MCP_GUIDE_LINK: Final = "integrations/agents/mcp/README.md"
AGENT_COMMAND_PAGES: Final = (
    REPO / "integrations" / "agents" / "AGENTS.md",
    REPO / "integrations" / "agents" / "claude-code" / "docsearch.md",
)
PUBLIC_PAGES: Final = (REPO / "README.md", REPO / "docs" / "features.md")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _tool_names() -> list[str]:
    # Only the tool names are read here; the services are never called.
    registry = build_registry(
        search=cast(SearchService, None),
        pages=cast(PageTextService, None),
        status=cast(StatusService, None),
        roots=(),
        invoices=cast(InvoiceListService, None),
        contracts=cast(ContractService, None),
    )
    return [tool.name for tool in registry.listed(AgentAccess.TEXT)]


def _mcp_subcommands() -> list[str]:
    root = cast(click.Group, typer.main.get_command(app))
    mcp_group = cast(click.Group, root.commands["mcp"])
    return sorted(mcp_group.commands)


def _access_values() -> list[str]:
    return [access.value for access in AgentAccess]


def test_the_tool_list_is_the_full_set_of_tools() -> None:
    assert _tool_names() == [
        "search_documents",
        "read_page",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]


def test_the_mcp_group_has_the_seven_commands() -> None:
    assert _mcp_subcommands() == [
        "approve",
        "clients",
        "config",
        "disable",
        "enable",
        "revoke",
        "serve",
    ]


def test_every_tool_is_in_the_tool_reference_and_the_english_guide() -> None:
    agent_tools = _read(AGENT_TOOLS)
    guide = _read(USER_GUIDE)
    for name in _tool_names():
        assert f"`{name}`" in agent_tools, name
        assert f"`{name}`" in guide, name


def test_every_access_level_is_in_the_tool_reference_and_the_english_guide() -> None:
    agent_tools = _read(AGENT_TOOLS)
    guide = _read(USER_GUIDE)
    for value in _access_values():
        assert f"`{value}`" in agent_tools, value
        assert f"`{value}`" in guide, value


def test_every_mcp_command_is_in_the_tool_reference_and_both_guides() -> None:
    pages = {
        "docs/agent-tools.md": _read(AGENT_TOOLS),
        "docs/user-guide.md": _read(USER_GUIDE),
        "docs/user-guide.vi.md": _read(USER_GUIDE_VI),
    }
    for name in _mcp_subcommands():
        for page, text in pages.items():
            assert f"mcp {name}" in text, f"{name} missing from {page}"


def test_the_cloud_and_text_warnings_are_verbatim_in_the_english_guide() -> None:
    guide = _read(USER_GUIDE)
    assert CLOUD_WARNING in guide
    assert TEXT_WARNING in guide


def test_the_vietnamese_warnings_are_verbatim_in_the_vietnamese_guide() -> None:
    with VI_TOML.open("rb") as handle:
        agents = tomllib.load(handle)["agents"]
    guide = _read(USER_GUIDE_VI)
    assert agents["warning_cloud"] in guide
    assert agents["warning_text"] in guide


def test_the_english_guide_puts_mcp_before_the_agent_command() -> None:
    guide = _read(USER_GUIDE)
    assert guide.index("AI agent apps (MCP) \N{EN DASH} recommended") < guide.index(
        "Alternative: the agent command"
    )


def test_the_agent_command_pages_point_to_mcp_first() -> None:
    for page in AGENT_COMMAND_PAGES:
        text = _read(page)
        paragraph = next(part for part in text.split("\n\n") if MCP_GUIDE_LINK in part)
        assert text.index(MCP_GUIDE_LINK) < text.index("\n## "), page.name
        assert "gives no document text unless you allow it" in paragraph, page.name


def test_the_public_pages_link_the_mcp_guide_and_state_the_warning() -> None:
    for page in PUBLIC_PAGES:
        assert MCP_GUIDE_LINK in _read(page), page.name
    readme = _read(REPO / "README.md")
    assert "Agent access is therefore off until you accept a warning" in readme
    features = _read(REPO / "docs" / "features.md")
    assert "off until you accept a warning" in features
