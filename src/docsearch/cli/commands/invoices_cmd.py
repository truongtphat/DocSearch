"""``docsearch invoices``: list, show and export the e-invoices (M13-T09, D-083).

Each command parses its options, makes one ``InvoiceService`` call and prints. The filters become
an ``InvoiceQuery``, which checks its own rules; a value it refuses (or a value that is not a plain
decimal or a real date) is a usage error, exit 2. ``list`` exits 5 when nothing matches, after the
output. ``--json`` output is on stdout; the messages go to stderr.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Annotated

import typer

from docsearch.cli.commands import invoices_print as view
from docsearch.cli.commands.filter_values import MAX_ROW, is_id, parse_id
from docsearch.cli.commands.invoices_filters import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    Filters,
    SortChoice,
    build_query,
    usage_error,
)
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    call_or_exit,
    exit_code_for,
    print_error,
    print_json,
    print_status,
)
from docsearch.common.errors import DocSearchError
from docsearch.common.paths import cli_command
from docsearch.domain.invoice_query import InvoiceDetail, InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.services.export import TargetExistsError
from docsearch.services.invoices import InvoiceService

EXCEL_SUFFIX = ".xlsx"

invoices_app = typer.Typer(
    name="invoices",
    help="List, show and export the e-invoices in your folders (XML files).",
    no_args_is_help=True,
)


def register(app: typer.Typer) -> None:
    """Add the ``invoices`` command group to the root app."""
    app.add_typer(invoices_app, name="invoices")


def _find(service: InvoiceService, ref: str) -> InvoiceDetail | None:
    """An invoice by its ID (digits only) or by the path of its XML file."""
    if is_id(ref):
        row_id = parse_id(ref)
        return None if row_id is None else service.show(row_id)
    return service.show_by_path(Path(ref).absolute())


def _json_rows(service: InvoiceService, page_ids: list[int]) -> list[dict[str, object]]:
    """The Invoice rows of the ids; an invoice removed while listing is reported and left out."""
    rows: list[dict[str, object]] = []
    for invoice_id in page_ids:
        detail = call_or_exit(partial(service.show, invoice_id))
        if detail is None:
            print_status("warning: an invoice was removed while listing; it is left out")
            continue
        rows.append(view.invoice_row(detail))
    return rows


@invoices_app.command("list")
def list_invoices(
    ctx: typer.Context,
    *,
    seller: Annotated[
        str | None,
        typer.Option("--seller", help="Part of the seller name; accents and case are ignored."),
    ] = None,
    buyer: Annotated[
        str | None,
        typer.Option("--buyer", help="Part of the buyer name; accents and case are ignored."),
    ] = None,
    tax_code: Annotated[
        str | None,
        typer.Option("--tax-code", help="Seller or buyer tax code; spaces are ignored."),
    ] = None,
    minimum: Annotated[
        str | None,
        typer.Option("--min", help="Lowest total, a plain number such as 1000000 or 1000.50."),
    ] = None,
    maximum: Annotated[
        str | None,
        typer.Option("--max", help="Highest total, a plain number (inclusive)."),
    ] = None,
    period: Annotated[
        Period | None,
        typer.Option(
            "--period",
            case_sensitive=False,
            help="Issue date in a quick period: " + ", ".join(p.value for p in Period) + ".",
        ),
    ] = None,
    date_from: Annotated[
        str | None,
        typer.Option("--from", help="First issue date, YYYY-MM-DD (inclusive)."),
    ] = None,
    date_to: Annotated[
        str | None,
        typer.Option("--to", help="Last issue date, YYYY-MM-DD (inclusive)."),
    ] = None,
    flagged: Annotated[
        bool, typer.Option("--flagged", help="Only invoices with a failed check.")
    ] = False,
    currency: Annotated[
        str | None, typer.Option("--currency", help="Currency code, for example VND or USD.")
    ] = None,
    sort: Annotated[
        SortChoice,
        typer.Option(
            "--sort",
            case_sensitive=False,
            help="Order: date-desc (default), date-asc, total-desc, total-asc or seller.",
        ),
    ] = SortChoice.DATE_DESC,
    limit: Annotated[
        int,
        typer.Option("--limit", min=1, max=MAX_LIMIT, help=f"Rows to show (1-{MAX_LIMIT})."),
    ] = DEFAULT_LIMIT,
    offset: Annotated[
        int, typer.Option("--offset", min=0, max=MAX_ROW, help="Rows to skip, for the next page.")
    ] = 0,
) -> None:
    """List the invoices that match the filters, with totals per currency."""
    cli = get_context(ctx)
    service = load_container(ctx).invoices
    filters = Filters(
        seller,
        buyer,
        tax_code,
        minimum,
        maximum,
        period,
        date_from,
        date_to,
        flagged,
        currency,
        sort,
        limit,
        offset,
    )
    query = build_query(filters)
    page = call_or_exit(lambda: service.list(query))
    totals = call_or_exit(lambda: service.totals(query))
    if cli.as_json:
        rows = _json_rows(service, [item.id for item in page.items])
        print_json(view.list_dict(query, sort.value, page, rows, totals))
    else:
        view.print_list_text(page, totals)
    if page.total == 0:  # nothing found: exit 5 after the output (D-083)
        raise typer.Exit(code=ExitCode.NO_RESULTS)


@invoices_app.command("show")
def show_invoice(
    ctx: typer.Context,
    ref: Annotated[
        str, typer.Argument(help="Invoice ID from the list, or the path of its XML file.")
    ],
) -> None:
    """Show one invoice: parties, items, rates, totals, flags and its PDF."""
    cli = get_context(ctx)
    service = load_container(ctx).invoices
    detail = call_or_exit(lambda: _find(service, ref))
    if detail is None:
        usage_error(f"No invoice with that ID or file. Run: {cli_command()} invoices list")
    if cli.as_json:
        print_json(view.detail_dict(detail))
    else:
        view.print_detail_text(detail)


@invoices_app.command("export")
def export_invoices(
    ctx: typer.Context,
    file: Annotated[Path, typer.Argument(help="Excel file to write, for example invoices.xlsx.")],
    *,
    overwrite: Annotated[
        bool, typer.Option("--overwrite", help="Replace the file when it already exists.")
    ] = False,
    seller: Annotated[str | None, typer.Option("--seller", help="Seller name part.")] = None,
    buyer: Annotated[str | None, typer.Option("--buyer", help="Buyer name part.")] = None,
    tax_code: Annotated[str | None, typer.Option("--tax-code", help="Tax code.")] = None,
    minimum: Annotated[str | None, typer.Option("--min", help="Lowest total.")] = None,
    maximum: Annotated[str | None, typer.Option("--max", help="Highest total.")] = None,
    period: Annotated[
        Period | None,
        typer.Option("--period", case_sensitive=False, help="Quick period on the issue date."),
    ] = None,
    date_from: Annotated[str | None, typer.Option("--from", help="First date, YYYY-MM-DD.")] = None,
    date_to: Annotated[str | None, typer.Option("--to", help="Last date, YYYY-MM-DD.")] = None,
    flagged: Annotated[bool, typer.Option("--flagged", help="Only flagged invoices.")] = False,
    currency: Annotated[str | None, typer.Option("--currency", help="Currency code.")] = None,
    sort: Annotated[
        SortChoice,
        typer.Option("--sort", case_sensitive=False, help="Order of the rows."),
    ] = SortChoice.DATE_DESC,
) -> None:
    """Write the matching invoices to an Excel file (Invoices, Lines and Flags sheets)."""
    cli = get_context(ctx)
    service = load_container(ctx).invoices
    filters = Filters(
        seller,
        buyer,
        tax_code,
        minimum,
        maximum,
        period,
        date_from,
        date_to,
        flagged,
        currency,
        sort,
        DEFAULT_LIMIT,
        0,
    )
    query = build_query(filters)
    target = file.absolute()
    if target.suffix.lower() != EXCEL_SUFFIX:
        usage_error(f"the file must end with {EXCEL_SUFFIX}")
    count = _export(service, query, target, overwrite)
    if cli.as_json:
        print_json(view.export_dict(count, target))
    else:
        view.print_export_text(count, target)


def _export(service: InvoiceService, query: InvoiceQuery, target: Path, overwrite: bool) -> int:
    """Write the workbook. An existing file without ``--overwrite`` is a usage error (exit 2)."""
    try:
        return service.export_xlsx(query, target, overwrite=overwrite)
    except TargetExistsError:
        usage_error(f"{target.name} already exists; use --overwrite to replace it")
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc
