"""``docsearch fields``: confirm, correct, reject or undo a value DocSearch read.

Each command finds the record, checks that the field exists, makes one ``FieldAnswerService`` call
and prints. A bare number names a contract only (record ids of contracts). An invoice record read
from a PDF or scan needs its ref ``r12`` or the path of its file; values read from an XML invoice
cannot be answered. Every rule lives in the service. A refused answer (a bad value, a value read
again, nothing to undo, an unknown record or field, a ref that names no answerable record) is a
usage error: one plain line on stderr and exit 2. ``--json`` prints the documented Contract field
object on stdout.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from docsearch.cli.commands.contracts_cmd import find_contract
from docsearch.cli.commands.contracts_print import NO_CELL, field_dict, value_text
from docsearch.cli.commands.filter_values import usage_error
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import JSON_SCHEMA_VERSION, call_or_exit, print_json, print_status
from docsearch.common.errors import FieldAnswerError
from docsearch.common.paths import cli_command
from docsearch.domain.contract_query import ContractDetail
from docsearch.domain.document_fields import DocumentField
from docsearch.domain.document_lists import StoredDocument
from docsearch.domain.invoice_record import InvoiceRecordDetail, RefKind, parse_ref
from docsearch.services.container import Container
from docsearch.services.field_answers import FieldAnswerService

FieldKey = tuple[str, int]
Act = Callable[[FieldAnswerService, int, FieldKey], DocumentField]

fields_app = typer.Typer(
    name="fields",
    help="Confirm, correct or reject a value DocSearch read.",
    no_args_is_help=True,
)


@dataclass(frozen=True, slots=True)
class _Target:
    """The record an answer is about: its id, its stored fields, its file and what it is called."""

    record_id: int
    stored: StoredDocument
    path: Path
    label: str


def register(app: typer.Typer) -> None:
    """Add the ``fields`` command group to the root app."""
    app.add_typer(fields_app, name="fields")


def _of_contract(detail: ContractDetail) -> _Target:
    return _Target(detail.row.summary.id, detail.stored, detail.path, "contract")


def _of_invoice(detail: InvoiceRecordDetail) -> _Target:
    return _Target(detail.id, detail.stored, detail.path, "invoice")


def _xml_refusal(subject: str) -> NoReturn:
    """Values read from an XML cannot be answered: one line, exit 2."""
    usage_error(f"Values from an XML cannot be answered; {subject}.")


def _bare_number(container: Container, number: int) -> _Target:
    """A bare number names a contract only; an invoice needs its ref (``r12``) or its path."""
    contract = container.contracts.show(number)
    if contract is not None:
        return _of_contract(contract)
    if container.invoices.show(number) is not None:
        _xml_refusal(f"{number} is an XML invoice")
    if container.invoice_list.show_record(number) is not None:
        usage_error(f"{number} is an invoice record: write r{number} for it, or its file path.")
    usage_error(_not_found())


def _by_path(container: Container, ref: str) -> _Target:
    """The contract, else the PDF or scan record, of a file path; an XML file is refused."""
    contract = find_contract(container.contracts, ref)
    if contract is not None:
        return _of_contract(contract)
    path = Path(ref).absolute()
    record = container.invoice_list.show_record_by_path(path)
    if record is not None:
        return _of_invoice(record)
    if container.invoices.show_by_path(path) is not None:
        _xml_refusal(f"{ref} is an XML invoice")
    if container.invoice_list.cover_of_path(path) is not None:
        _xml_refusal(f"{ref} is the same invoice as an XML invoice")
    usage_error(_not_found())


def find_target(container: Container, ref: str) -> _Target:
    """The record a ref names: ``12`` a contract, ``r12`` an invoice record, or a file path.

    A refused ref (an XML invoice, a bare number of an invoice record) or an unknown one exits 2
    with one line; nothing is stored in either case.
    """
    parsed = parse_ref(ref)
    if parsed is None:
        return _by_path(container, ref)
    if parsed.kind is RefKind.RECORD:
        record = container.invoice_list.show_record(parsed.id)
        if record is None:
            usage_error(_not_found())
        return _of_invoice(record)
    return _bare_number(container, parsed.id)


def _key(target: _Target, name: str, position: int) -> FieldKey:
    """The key of field ``name`` at ``position`` (1-based); an unknown field is a usage error."""
    record = target.stored.record
    index = position - 1
    if record.get(name, index) is None:
        names = sorted({item.read.name for item in record.fields})
        usage_error(
            f"this {target.label} has no field {name} at position {position}; "
            f"its fields are: {', '.join(names) or 'none'}"
        )
    return (name, index)


def _not_found() -> str:
    """The one line of an unknown ref: where to list the contracts and the invoices."""
    cli = cli_command()
    return (
        "No contract or invoice with that ID or file. "
        f"Run: {cli} contracts list (contracts) or {cli} invoices list (invoices)."
    )


def _refusals_as_usage(action: Callable[[], DocumentField]) -> DocumentField:
    """A refused answer becomes a usage error (exit 2); other errors pass on unchanged."""
    try:
        return action()
    except FieldAnswerError as exc:
        usage_error(str(exc))


def _run(ctx: typer.Context, ref: str, name: str, position: int, act: Act) -> None:
    cli = get_context(ctx)
    container = load_container(ctx)
    target = call_or_exit(lambda: find_target(container, ref))
    key = _key(target, name, position)
    field = call_or_exit(
        lambda: _refusals_as_usage(lambda: act(container.field_answers, target.record_id, key))
    )
    if cli.as_json:
        print_json(
            {
                "schema_version": JSON_SCHEMA_VERSION,
                "id": target.record_id,
                "file": str(target.path),
                "field": field_dict(field),
            }
        )
    else:
        value = value_text(field.effective)
        typer.echo(
            f"{name} {position}: {NO_CELL if value is None else value} ({field.state.value})"
        )
        # Contract and XML invoice numbers overlap: always say which document was answered.
        print_status(f"{target.label} {target.record_id}: {target.path.name}")


REF_HELP = (
    "Contract ID from contracts list, invoice record ref (r12) from invoices list, "
    "or the path of the file."
)
FIELD_HELP = (
    "Field name as contracts show or invoices show prints it, "
    "for example contract_value or party_name."
)
POSITION_HELP = "Which one when the field repeats: 1 for the first party, 2 for the second."


@fields_app.command("confirm")
def confirm_field(
    ctx: typer.Context,
    ref: Annotated[str, typer.Argument(help=REF_HELP)],
    name: Annotated[str, typer.Argument(metavar="FIELD", help=FIELD_HELP)],
    *,
    position: Annotated[int, typer.Option("--position", min=1, help=POSITION_HELP)] = 1,
) -> None:
    """Confirm the value DocSearch read: it is used as read, and marked confirmed."""
    _run(ctx, ref, name, position, lambda svc, rid, key: svc.confirm(rid, key))


@fields_app.command("correct", context_settings={"ignore_unknown_options": True})
def correct_field(
    ctx: typer.Context,
    ref: Annotated[str, typer.Argument(help=REF_HELP)],
    name: Annotated[str, typer.Argument(metavar="FIELD", help=FIELD_HELP)],
    text: Annotated[str, typer.Argument(metavar="VALUE", help="The right value, as written.")],
    *,
    position: Annotated[int, typer.Option("--position", min=1, help=POSITION_HELP)] = 1,
) -> None:
    """Store the right value in place of the one read. A VALUE may start with a minus sign."""
    _run(ctx, ref, name, position, lambda svc, rid, key: svc.correct(rid, key, text))


@fields_app.command("reject")
def reject_field(
    ctx: typer.Context,
    ref: Annotated[str, typer.Argument(help=REF_HELP)],
    name: Annotated[str, typer.Argument(metavar="FIELD", help=FIELD_HELP)],
    *,
    position: Annotated[int, typer.Option("--position", min=1, help=POSITION_HELP)] = 1,
) -> None:
    """Reject the value DocSearch read: it then counts in no list, total or export."""
    _run(ctx, ref, name, position, lambda svc, rid, key: svc.reject(rid, key))


@fields_app.command("undo")
def undo_field(
    ctx: typer.Context,
    ref: Annotated[str, typer.Argument(help=REF_HELP)],
    name: Annotated[str, typer.Argument(metavar="FIELD", help=FIELD_HELP)],
    *,
    position: Annotated[int, typer.Option("--position", min=1, help=POSITION_HELP)] = 1,
) -> None:
    """Undo the answer: the value as read is in use again."""
    _run(ctx, ref, name, position, lambda svc, rid, key: svc.undo(rid, key))
