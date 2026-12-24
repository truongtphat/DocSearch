-- Invoices read from PDFs in one list with the e-invoices (M15-T28, D-116, D-117, D-118).
-- invoice_records holds, for each document_records row of type invoice, the identity of the
-- invoice (serial, number, seller tax code) and its amounts, from the effective values. The
-- list, the totals and the hiding of a PDF that an XML invoice already covers all read it.
-- settled = 1 only when serial, number, total and currency are settled (sure, confirmed or
-- corrected), the seller tax code is there, and a subtotal or VAT that is there is settled too.
-- Only settled amounts enter a total. The rows are written by the field pass
-- (docsearch/index/pdf_invoice_rows.py); records stored before this migration get theirs at
-- the next pass, because the reads are deleted below.
-- invoices gets serial_key and number_key (the same search forms as invoice_records): serial
-- upper case with white space removed; number with white space and leading zeros removed
-- ("000" gives "0"). White space here is the ASCII white space plus no-break space (char(160)),
-- figure space (char(8199)) and narrow no-break space (char(8239)), which PDF text often holds.
-- The SQL gives the same result as docsearch/index/invoice_keys.py for those characters; the new
-- rows get their keys from invoice_params.
-- Forward-only: never edit this file once released; add 0016_<name>.sql for changes.

CREATE TABLE invoice_records (
    record_id           INTEGER PRIMARY KEY REFERENCES document_records(id) ON DELETE CASCADE,
    form                TEXT,
    serial              TEXT,
    serial_key          TEXT,
    number_key          TEXT,
    seller_name         TEXT,
    seller_key          TEXT,
    seller_tax_code     TEXT,
    seller_tax_key      TEXT,
    seller_tax_settled  INTEGER NOT NULL DEFAULT 0 CHECK (seller_tax_settled IN (0, 1)),
    buyer_name          TEXT,
    buyer_key           TEXT,
    buyer_tax_code      TEXT,
    buyer_tax_key       TEXT,
    subtotal            TEXT,
    subtotal_minor      INTEGER,
    vat_total           TEXT,
    vat_minor           INTEGER,
    settled             INTEGER NOT NULL DEFAULT 0 CHECK (settled IN (0, 1))
);

ALTER TABLE invoices ADD COLUMN serial_key TEXT;
ALTER TABLE invoices ADD COLUMN number_key TEXT;

UPDATE invoices SET
    serial_key = NULLIF(upper(replace(replace(replace(replace(replace(replace(replace(replace(replace(serial, ' ', ''), char(9), ''), char(10), ''), char(13), ''), char(11), ''), char(12), ''), char(160), ''), char(8199), ''), char(8239), '')), ''),
    number_key = CASE WHEN replace(replace(replace(replace(replace(replace(replace(replace(replace(number, ' ', ''), char(9), ''), char(10), ''), char(13), ''), char(11), ''), char(12), ''), char(160), ''), char(8199), ''), char(8239), '') = '' THEN NULL
        ELSE COALESCE(NULLIF(ltrim(replace(replace(replace(replace(replace(replace(replace(replace(replace(number, ' ', ''), char(9), ''), char(10), ''), char(13), ''), char(11), ''), char(12), ''), char(160), ''), char(8199), ''), char(8239), ''), '0'), ''), '0') END;

-- Covers the hiding condition of a PDF record (invoice_list_queries.HIDDEN): both probes read it.
CREATE INDEX invoices_serial_number ON invoices(serial_key, number_key, seller_tax_key, total_minor, issue_date);
-- invoices_seller_key serves the seller sort. The side table has no index: the list reads its
-- records in stored order (invoice_list_queries) and no plan searches it by key.
CREATE INDEX invoices_seller_key ON invoices(seller_key, id);

DELETE FROM field_reads;
