"""``docsearch contracts``: list, show and export the contracts (M15-T09).

Each command parses its options, makes one ``ContractService`` call and prints. The filters become
a ``ContractQuery``, which checks its own rules; a value it refuses (or a value that is not a plain
decimal or a real date) is a usage error, exit 2. ``list`` exits 5 when nothing matches, after the
output. ``--json`` output is on stdout; the messages go to stderr.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from docsearch.cli.commands import contracts_print as view
from docsearch.cli.commands.contracts_filters import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    ContractFilters,
    ContractSortChoice,
    build_query,
)
from docsearch.cli.commands.filter_values import MAX_ROW, is_id, parse_id, usage_error
from docsearch.cli.commands.invoices_print import export_dict
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    call_or_exit,
    exit_code_for,
    print_error,
    print_json,
)
from docsearch.common.errors import DocSearchError
from docsearch.common.paths import cli_command
from docsearch.domain.contract_query import ContractDetail, ContractQuery
from docsearch.services.contracts import ContractService
from docsearch.services.export import TargetExistsError

EXCEL_SUFFIX = ".xlsx"

contracts_app = typer.Typer(
    name="contracts",
    help="List, show and export the contracts found in your PDF and Word files.",
    no_args_is_help=True,
)


def register(app: typer.Typer) -> None:
    """Add the ``contracts`` command group to the root app."""
    app.add_typer(contracts_app, name="contracts")


def find_contract(service: ContractService, ref: str) -> ContractDetail | None:
    """A contract by its ID (digits only) or by the path of its file; shared with ``fields``."""
    if is_id(ref):
        row_id = parse_id(ref)
        return None if row_id is None else service.show(row_id)
    return service.show_by_path(Path(ref).absolute())


@contracts_app.command("list")
def list_contracts(
    ctx: typer.Context,
    *,
    party: Annotated[
        str | None,
        typer.Option("--party", help="Part of a party name; accents and case are ignored."),
    ] = None,
    tax_code: Annotated[
        str | None,
        typer.Option("--tax-code", help="Tax code of a party; spaces are ignored."),
    ] = None,
    minimum: Annotated[
        str | None,
        typer.Option("--min", help="Lowest value, a plain number such as 1000000 or 1000.50."),
    ] = None,
    maximum: Annotated[
        str | None,
        typer.Option("--max", help="Highest value, a plain number (inclusive)."),
    ] = None,
    date_from: Annotated[
        str | None,
        typer.Option("--from", help="First signing date, YYYY-MM-DD (inclusive)."),
    ] = None,
    date_to: Annotated[
        str | None,
        typer.Option("--to", help="Last signing date, YYYY-MM-DD (inclusive)."),
    ] = None,
    ends_from: Annotated[
        str | None,
        typer.Option("--ends-from", help="First end date, YYYY-MM-DD (inclusive)."),
    ] = None,
    ends_to: Annotated[
        str | None,
        typer.Option("--ends-to", help="Last end date, YYYY-MM-DD (inclusive)."),
    ] = None,
    currency: Annotated[
        str | None, typer.Option("--currency", help="Currency code, for example VND or USD.")
    ] = None,
    needs_checking: Annotated[
        bool,
        typer.Option("--needs-checking", help="Only contracts with a value or date to check."),
    ] = False,
    sort: Annotated[
        ContractSortChoice,
        typer.Option(
            "--sort",
            case_sensitive=False,
            help="Order: date-desc (default), date-asc, value-desc, value-asc or end-asc.",
        ),
    ] = ContractSortChoice.DATE_DESC,
    limit: Annotated[
        int,
        typer.Option("--limit", min=1, max=MAX_LIMIT, help=f"Rows to show (1-{MAX_LIMIT})."),
    ] = DEFAULT_LIMIT,
    offset: Annotated[
        int, typer.Option("--offset", min=0, max=MAX_ROW, help="Rows to skip, for the next page.")
    ] = 0,
) -> None:
    """List the contracts that match the filters, with totals per currency."""
    cli = get_context(ctx)
    service = load_container(ctx).contracts
    filters = ContractFilters(
        party=party,
        tax_code=tax_code,
        minimum=minimum,
        maximum=maximum,
        date_from=date_from,
        date_to=date_to,
        ends_from=ends_from,
        ends_to=ends_to,
        currency=currency,
        needs_checking=needs_checking,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    query = build_query(filters)
    page = call_or_exit(lambda: service.list(query))
    totals = call_or_exit(lambda: service.totals(query))
    if cli.as_json:
        print_json(view.list_dict(query, sort.value, page, totals))
    else:
        view.print_list_text(page, totals)
    if page.total == 0:  # nothing found: exit 5 after the output (D-083)
        raise typer.Exit(code=ExitCode.NO_RESULTS)


@contracts_app.command("show")
def show_contract(
    ctx: typer.Context,
    ref: Annotated[str, typer.Argument(help="Contract ID from the list, or the path of its file.")],
) -> None:
    """Show one contract: its number, title, file and every field with its page and state."""
    cli = get_context(ctx)
    service = load_container(ctx).contracts
    detail = call_or_exit(lambda: find_contract(service, ref))
    if detail is None:
        usage_error(f"No contract with that ID or file. Run: {cli_command()} contracts list")
    if cli.as_json:
        print_json(view.detail_dict(detail))
    else:
        view.print_detail_text(detail)


@contracts_app.command("export")
def export_contracts(
    ctx: typer.Context,
    file: Annotated[Path, typer.Argument(help="Excel file to write, for example contracts.xlsx.")],
    *,
    overwrite: Annotated[
        bool, typer.Option("--overwrite", help="Replace the file when it already exists.")
    ] = False,
    party: Annotated[str | None, typer.Option("--party", help="Party name part.")] = None,
    tax_code: Annotated[str | None, typer.Option("--tax-code", help="Tax code.")] = None,
    minimum: Annotated[str | None, typer.Option("--min", help="Lowest value.")] = None,
    maximum: Annotated[str | None, typer.Option("--max", help="Highest value.")] = None,
    date_from: Annotated[str | None, typer.Option("--from", help="First date, YYYY-MM-DD.")] = None,
    date_to: Annotated[str | None, typer.Option("--to", help="Last date, YYYY-MM-DD.")] = None,
    ends_from: Annotated[
        str | None, typer.Option("--ends-from", help="First end date, YYYY-MM-DD.")
    ] = None,
    ends_to: Annotated[
        str | None, typer.Option("--ends-to", help="Last end date, YYYY-MM-DD.")
    ] = None,
    currency: Annotated[str | None, typer.Option("--currency", help="Currency code.")] = None,
    needs_checking: Annotated[
        bool, typer.Option("--needs-checking", help="Only contracts with a value or date to check.")
    ] = False,
    sort: Annotated[
        ContractSortChoice,
        typer.Option("--sort", case_sensitive=False, help="Order of the rows."),
    ] = ContractSortChoice.DATE_DESC,
) -> None:
    """Write the matching contracts to an Excel file (Contracts and Fields sheets)."""
    cli = get_context(ctx)
    service = load_container(ctx).contracts
    filters = ContractFilters(
        party=party,
        tax_code=tax_code,
        minimum=minimum,
        maximum=maximum,
        date_from=date_from,
        date_to=date_to,
        ends_from=ends_from,
        ends_to=ends_to,
        currency=currency,
        needs_checking=needs_checking,
        sort=sort,
        limit=DEFAULT_LIMIT,
        offset=0,
    )
    query = build_query(filters)
    target = file.absolute()
    if target.suffix.lower() != EXCEL_SUFFIX:
        usage_error(f"the file must end with {EXCEL_SUFFIX}")
    count = _export(service, query, target, overwrite)
    if cli.as_json:
        print_json(export_dict(count, target))
    else:
        view.print_export_text(count, target)


def _export(service: ContractService, query: ContractQuery, target: Path, overwrite: bool) -> int:
    """Write the workbook. An existing file without ``--overwrite`` is a usage error (exit 2)."""
    try:
        return service.export_xlsx(query, target, overwrite=overwrite)
    except TargetExistsError:
        usage_error(f"{target.name} already exists; use --overwrite to replace it")
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc
