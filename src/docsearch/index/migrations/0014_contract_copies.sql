-- Copies of one contract (M15-T22, D-117). A record gets a copy key when it has the four values
-- two copies share (see docsearch/index/copy_keys.py); NULL otherwise, and such a record is a
-- copy only of a record with the same content hash. The index on (doc_type, copy_key) serves
-- the copy count and the group of one contract.
-- The records stored before this migration have no key. Their field reads are deleted here, so
-- the next field pass reads every file again and stores the keys (replace_for_file writes them).
-- Answers in field_answers are kept: they are keyed by content hash and do not change.
-- Forward-only: never edit this file once released; add 0015_<name>.sql for changes.

ALTER TABLE document_records ADD COLUMN copy_key TEXT;

CREATE INDEX document_records_copy ON document_records(doc_type, copy_key);

DELETE FROM field_reads;
