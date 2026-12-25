"""Finding and printing one invoice or record for ``invoices show`` (M13-T09, M15-T14).

A ref (``12`` for an XML invoice, ``r12`` for a PDF or scan record) or the path of a file is looked
up through the services. A PDF or scan record hidden behind its XML invoice (D-119) is replaced by
that invoice, with one line on stderr saying so. Nothing here reads the index itself.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.cli.commands import invoice_records_print as rview
from docsearch.cli.commands import invoices_print as view
from docsearch.cli.output import call_or_exit, print_json, print_status
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import InvoiceRecordDetail, RefKind, parse_ref, ref_of
from docsearch.services.container import Container

type Shown = InvoiceDetail | InvoiceRecordDetail


def _by_path(container: Container, path: Path) -> Shown | None:
    """An XML invoice of the path, else a PDF or scan record, else the XML invoice covering it."""
    xml = container.invoices.show_by_path(path)
    if xml is not None:
        return xml
    record = container.invoice_list.show_record_by_path(path)
    if record is not None:
        return record
    return _covered_file(container, path)


def _covered_file(container: Container, path: Path) -> InvoiceDetail | None:
    """The XML invoice of a file with no PDF record (linked to it), with the same line."""
    cover = container.invoice_list.cover_of_path(path)
    if cover is None:
        return None
    print_status(f"{path} is the same invoice as XML invoice {cover}; showing that one.")
    return call_or_exit(lambda: container.invoices.show(cover))


def find_shown(container: Container, ref: str) -> Shown | None:
    """An invoice or record by its ref (see ``parse_ref``), or by the path of its file."""
    parsed = parse_ref(ref)
    if parsed is None:
        return _by_path(container, Path(ref).absolute())
    if parsed.kind is RefKind.XML:
        return container.invoices.show(parsed.id)
    return container.invoice_list.show_record(parsed.id)


def xml_for_hidden(container: Container, shown: Shown) -> Shown:
    """A record hidden behind its XML invoice gives way to that invoice, with one line saying so."""
    if not isinstance(shown, InvoiceRecordDetail) or shown.covered_by is None:
        return shown
    cover = shown.covered_by
    print_status(
        f"{ref_of(shown.row)} is the same invoice as XML invoice {cover}; showing that one."
    )
    xml = call_or_exit(lambda: container.invoices.show(cover))
    return shown if xml is None else xml


def print_shown(as_json: bool, shown: Shown) -> None:
    """One invoice as JSON or text: an XML invoice as before, a record with its fields."""
    if isinstance(shown, InvoiceRecordDetail):
        if as_json:
            print_json(rview.detail_dict(shown))
        else:
            rview.print_detail_text(shown)
    elif as_json:
        print_json(view.detail_dict(shown))
    else:
        view.print_detail_text(shown)
