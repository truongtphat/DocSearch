"""SQL text of the invoice tables (M13-T05): inserts, reads and the totals per currency.

Values travel as parameters; the only parts built in code are the WHERE clause and the sort
order of the list (``invoice_filters``). The repository in ``invoice_repository`` runs them.
"""

from __future__ import annotations

from docsearch.index.invoice_rows import INVOICE_COLUMNS

INSERT_INVOICE = """
INSERT INTO invoices (
    file_id, form, serial, number, issue_date, signing_date, currency, exchange_rate,
    seller_name, seller_tax_code, seller_tax_key, seller_address, seller_key,
    buyer_name, buyer_tax_code, buyer_tax_key, buyer_address, buyer_person, buyer_key,
    subtotal, vat_total, discount_total, total, subtotal_minor, vat_minor, total_minor,
    total_in_words, tax_authority_code, signature_present, kind, related_invoice, flag_count,
    serial_key, number_key
) VALUES (
    :file_id, :form, :serial, :number, :issue_date, :signing_date, :currency, :exchange_rate,
    :seller_name, :seller_tax_code, :seller_tax_key, :seller_address, :seller_key,
    :buyer_name, :buyer_tax_code, :buyer_tax_key, :buyer_address, :buyer_person, :buyer_key,
    :subtotal, :vat_total, :discount_total, :total, :subtotal_minor, :vat_minor, :total_minor,
    :total_in_words, :tax_authority_code, :signature_present, :kind, :related_invoice,
    :flag_count, :serial_key, :number_key
)
"""
INSERT_LINE = (
    "INSERT INTO invoice_lines (invoice_id, position, number, name, unit, quantity, unit_price, "
    "discount, amount, vat_rate, is_discount_line) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
INSERT_RATE = (
    "INSERT INTO invoice_rates (invoice_id, position, vat_rate, taxable_amount, vat_amount) "
    "VALUES (?, ?, ?, ?, ?)"
)
INSERT_FLAG = (
    "INSERT INTO invoice_flags (invoice_id, position, code, message_key, values_json) "
    "VALUES (?, ?, ?, ?, ?)"
)
SELECT_INVOICE = f"SELECT {', '.join(INVOICE_COLUMNS)} FROM invoices WHERE id = ?"
SELECT_LINES = (
    "SELECT number, name, unit, quantity, unit_price, discount, amount, vat_rate, "
    "is_discount_line FROM invoice_lines WHERE invoice_id = ? ORDER BY position"
)
SELECT_RATES = (
    "SELECT vat_rate, taxable_amount, vat_amount FROM invoice_rates "
    "WHERE invoice_id = ? ORDER BY position"
)
SELECT_FLAGS = (
    "SELECT code, message_key, values_json FROM invoice_flags "
    "WHERE invoice_id = ? ORDER BY position"
)
TOTALS_SQL = (
    "SELECT i.currency, COUNT(*), SUM(i.subtotal_minor), SUM(i.vat_minor), SUM(i.total_minor) "
    "FROM invoices i WHERE {where} GROUP BY i.currency ORDER BY i.currency"
)
