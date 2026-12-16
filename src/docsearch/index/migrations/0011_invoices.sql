-- Parsed e-invoices, one per indexed XML file (M13-T05, D-085).
-- Amounts are decimal text (exact, as written); *_minor columns are integer minor units
-- (amount x 100, rounded half up) used only for sorting and ranges. Tax codes are stored as
-- written (seller_tax_code, buyer_tax_code); seller_tax_key / buyer_tax_key hold the same code
-- with all whitespace removed (NULL when the code is NULL), and the filters and indexes use them.
-- seller_key / buyer_key hold the folded party names (search form, M2-T03).
-- Forward-only: never edit this file once released; add 0012_<name>.sql for changes.
-- Dates are ISO-8601 text (YYYY-MM-DD).

CREATE TABLE invoices (
    id                  INTEGER PRIMARY KEY,
    file_id             INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    form                TEXT    NOT NULL,
    serial              TEXT    NOT NULL,
    number              TEXT    NOT NULL,
    issue_date          TEXT    NOT NULL,
    signing_date        TEXT,
    currency            TEXT    NOT NULL,
    exchange_rate       TEXT,
    seller_name         TEXT    NOT NULL,
    seller_tax_code     TEXT,
    seller_tax_key      TEXT,
    seller_address      TEXT,
    seller_key          TEXT    NOT NULL,
    buyer_name          TEXT    NOT NULL,
    buyer_tax_code      TEXT,
    buyer_tax_key       TEXT,
    buyer_address       TEXT,
    buyer_person        TEXT,
    buyer_key           TEXT    NOT NULL,
    subtotal            TEXT,
    vat_total           TEXT,
    discount_total      TEXT,
    total               TEXT    NOT NULL,
    subtotal_minor      INTEGER,
    vat_minor           INTEGER,
    total_minor         INTEGER NOT NULL,
    total_in_words      TEXT,
    tax_authority_code  TEXT,
    signature_present   INTEGER NOT NULL CHECK (signature_present IN (0, 1)),
    kind                TEXT    NOT NULL,
    related_invoice     TEXT,
    pdf_file_id         INTEGER REFERENCES files(id) ON DELETE SET NULL,
    pdf_link            TEXT    NOT NULL DEFAULT 'none',
    flag_count          INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE invoice_lines (
    invoice_id          INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    number              INTEGER,
    name                TEXT    NOT NULL,
    unit                TEXT,
    quantity            TEXT,
    unit_price          TEXT,
    discount            TEXT,
    amount              TEXT,
    vat_rate            TEXT,
    is_discount_line    INTEGER NOT NULL,
    PRIMARY KEY (invoice_id, position)
);

CREATE TABLE invoice_rates (
    invoice_id          INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    vat_rate            TEXT    NOT NULL,
    taxable_amount      TEXT    NOT NULL,
    vat_amount          TEXT,
    PRIMARY KEY (invoice_id, position)
);

CREATE TABLE invoice_flags (
    invoice_id          INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    code                TEXT    NOT NULL,
    message_key         TEXT    NOT NULL,
    values_json         TEXT    NOT NULL,
    PRIMARY KEY (invoice_id, position)
);

CREATE INDEX invoice_flags_code ON invoice_flags(code, invoice_id);
CREATE INDEX invoices_seller_tax ON invoices(seller_tax_key, issue_date);
CREATE INDEX invoices_buyer_tax ON invoices(buyer_tax_key, issue_date);
CREATE INDEX invoices_date ON invoices(issue_date, id);
CREATE INDEX invoices_total ON invoices(total_minor, id);
CREATE INDEX invoices_pdf ON invoices(pdf_file_id);
