-- The "needs checking" filter of the contract list (M15-T42, D-114). The filter and the count of
-- the records with a field to check run on (doc_type, check_count); without this index every
-- count scans the whole table. The index serves the condition check_count > 0 of one type.
-- No data changes: the stored records and their reads are kept, nothing has to be read again.
-- Forward-only: never edit this file once released; add 0018_<name>.sql for changes.

CREATE INDEX document_records_check ON document_records(doc_type, check_count);
