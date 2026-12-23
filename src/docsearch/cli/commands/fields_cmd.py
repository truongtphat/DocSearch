"""``docsearch fields``: confirm, correct, reject or undo a value DocSearch read (M15-T10).

Each command finds the contract (the lookup is shared with ``contracts show``), checks that the
field exists, makes one ``FieldAnswerService`` call and prints. Every rule lives in the service.
A refused answer (a bad value, a value read again, nothing to undo, an unknown record or field)
is a usage error: one plain line on stderr and exit 2. ``--json`` prints the documented Contract
field object on stdout.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer

from docsearch.cli.commands.contracts_cmd import find_contract
from docsearch.cli.commands.contracts_print import NO_CELL, field_dict, value_text
from docsearch.cli.commands.filter_values import usage_error
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import JSON_SCHEMA_VERSION, call_or_exit, print_json
from docsearch.common.errors import FieldAnswerError
from docsearch.common.paths import cli_command
from docsearch.domain.contract_query import ContractDetail
from docsearch.domain.document_fields import DocumentField
from docsearch.services.field_answers import FieldAnswerService

FieldKey = tuple[str, int]
Act = Callable[[FieldAnswerService, int, FieldKey], DocumentField]

fields_app = typer.Typer(
    name="fields",
    help="Confirm, correct or reject a value DocSearch read.",
    no_args_is_help=True,
)


def register(app: typer.Typer) -> None:
    """Add the ``fields`` command group to the root app."""
    app.add_typer(fields_app, name="fields")


def _key(detail: ContractDetail, name: str, position: int) -> FieldKey:
    """The key of field ``name`` at ``position`` (1-based); an unknown field is a usage error."""
    record = detail.stored.record
    index = position - 1
    if record.get(name, index) is None:
        names = sorted({item.read.name for item in record.fields})
        usage_error(
            f"this contract has no field {name} at position {position}; "
            f"its fields are: {', '.join(names) or 'none'}"
        )
    return (name, index)


def _refusals_as_usage(action: Callable[[], DocumentField]) -> DocumentField:
    """A refused answer becomes a usage error (exit 2); other errors pass on unchanged."""
    try:
        return action()
    except FieldAnswerError as exc:
        usage_error(str(exc))


def _run(ctx: typer.Context, ref: str, name: str, position: int, act: Act) -> None:
    cli = get_context(ctx)
    container = load_container(ctx)
    detail = call_or_exit(lambda: find_contract(container.contracts, ref))
    if detail is None:
        usage_error(f"No contract with that ID or file. Run: {cli_command()} contracts list")
    key = _key(detail, name, position)
    record_id = detail.row.summary.id
    field = call_or_exit(
        lambda: _refusals_as_usage(lambda: act(container.field_answers, record_id, key))
    )
    if cli.as_json:
        print_json(
            {
                "schema_version": JSON_SCHEMA_VERSION,
                "id": record_id,
                "file": str(detail.path),
                "field": field_dict(field),
            }
        )
    else:
        value = value_text(field.effective)
        typer.echo(
            f"{name} {position}: {NO_CELL if value is None else value} ({field.state.value})"
        )


REF_HELP = "Contract ID from the list, or the path of its file."
FIELD_HELP = "Field name as contracts show prints it, for example contract_value or party_name."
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
