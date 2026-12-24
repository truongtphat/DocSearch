-- Invoice checks of the invoices read from PDFs and scans (M15-T29, D-118, D-119).
-- invoice_record_flags holds the failed checks of a document_records row of type invoice, in check
-- order (position), as invoice_flags does for the e-invoices. A record has its flags written in the
-- same transaction as the record, and an answer (or its undo) renews them for every file with the
-- same content. Only the checks whose values are all settled run (docsearch/invoices/checks/partial.py).
-- The reads are deleted below: records stored before this migration get their flags, and the
-- scans their link, at the next field pass. Answers stay.
-- Forward-only: never edit this file once released; add 0017_<name>.sql for changes.

CREATE TABLE invoice_record_flags (
    record_id           INTEGER NOT NULL REFERENCES document_records(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    code                TEXT    NOT NULL,
    message_key         TEXT    NOT NULL,
    values_json         TEXT    NOT NULL,
    PRIMARY KEY (record_id, position)
);

DELETE FROM field_reads;
