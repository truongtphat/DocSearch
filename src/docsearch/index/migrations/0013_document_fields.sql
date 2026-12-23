-- Contract fields as stored (M15-T06, D-114): one record per indexed file, the values read from
-- it, the parties, the answers people gave and the note that a file was looked at.
-- document_records holds the list columns: the EFFECTIVE values (answers applied), so lists,
-- filters and totals run in SQL. document_fields holds the values as read, never changed by an
-- answer. field_answers keeps the answers by content hash; it has no foreign key, so an answer
-- outlives its record and is removed only by prune() once no file has its hash.
-- Amounts are decimal text (exact); value_minor is integer minor units (sort, range and sums).
-- An amount that minor units cannot hold exactly keeps its text, has value_minor NULL and is
-- never settled. value_settled = 1 needs a settled amount and a settled currency.
-- Dates are ISO-8601 text (YYYY-MM-DD). Reasons are a JSON list of lower snake case codes.
-- Forward-only: never edit this file once released; add 0014_<name>.sql for changes.

CREATE TABLE document_records (
    id              INTEGER PRIMARY KEY,
    file_id         INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    content_hash    TEXT    NOT NULL,
    doc_type        TEXT    NOT NULL CHECK (doc_type IN ('contract', 'invoice')),
    source          TEXT    NOT NULL CHECK (source IN ('text', 'scan', 'word')),
    rules_version   INTEGER NOT NULL CHECK (rules_version >= 1),
    title           TEXT,
    number          TEXT,
    main_date       TEXT,
    end_date        TEXT,
    currency        TEXT,
    value           TEXT,
    value_minor     INTEGER,
    value_settled   INTEGER NOT NULL DEFAULT 0 CHECK (value_settled IN (0, 1)),
    check_count     INTEGER NOT NULL DEFAULT 0 CHECK (check_count >= 0),
    CHECK (value_settled = 0 OR (value_minor IS NOT NULL AND currency IS NOT NULL)),
    CHECK (value_minor IS NULL OR value IS NOT NULL)
);

CREATE TABLE document_fields (
    record_id   INTEGER NOT NULL REFERENCES document_records(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    position    INTEGER NOT NULL CHECK (position >= 0),
    raw         TEXT    NOT NULL,
    value_kind  TEXT    NOT NULL CHECK (value_kind IN ('text', 'date', 'decimal')),
    value       TEXT    NOT NULL,
    page        INTEGER NOT NULL CHECK (page >= 1),
    level       TEXT    NOT NULL CHECK (level IN ('sure', 'check')),
    reasons     TEXT    NOT NULL,
    span_start  INTEGER,
    span_end    INTEGER,
    box_x0      REAL,
    box_y0      REAL,
    box_x1      REAL,
    box_y1      REAL,
    PRIMARY KEY (record_id, name, position),
    CHECK ((span_start IS NULL) = (span_end IS NULL)),
    CHECK ((box_x0 IS NULL) = (box_y0 IS NULL) AND (box_x0 IS NULL) = (box_x1 IS NULL)
           AND (box_x0 IS NULL) = (box_y1 IS NULL)),
    CHECK (span_start IS NOT NULL OR box_x0 IS NOT NULL)
);

CREATE TABLE document_parties (
    record_id   INTEGER NOT NULL REFERENCES document_records(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL CHECK (position >= 0),
    name_key    TEXT,
    tax_key     TEXT,
    PRIMARY KEY (record_id, position)
);

CREATE TABLE field_answers (
    content_hash    TEXT    NOT NULL,
    doc_type        TEXT    NOT NULL CHECK (doc_type IN ('contract', 'invoice')),
    name            TEXT    NOT NULL,
    position        INTEGER NOT NULL CHECK (position >= 0),
    state           TEXT    NOT NULL CHECK (state IN ('confirmed', 'corrected', 'rejected')),
    answered_at     TEXT    NOT NULL,
    read_kind       TEXT    NOT NULL CHECK (read_kind IN ('text', 'date', 'decimal')),
    read_value      TEXT    NOT NULL,
    value_kind      TEXT    CHECK (value_kind IN ('text', 'date', 'decimal')),
    value           TEXT,
    PRIMARY KEY (content_hash, doc_type, name, position),
    CHECK ((state = 'corrected') = (value IS NOT NULL)),
    CHECK ((value IS NULL) = (value_kind IS NULL))
);

CREATE TABLE field_reads (
    file_id         INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
    content_hash    TEXT    NOT NULL,
    rules_version   INTEGER NOT NULL CHECK (rules_version >= 1),
    outcome         TEXT    NOT NULL CHECK (outcome IN ('record', 'none', 'failed')),
    reason          TEXT,
    read_at         TEXT    NOT NULL
);

-- Sorts: NULLs last in both directions. DESC scans the plain index backwards; ASC uses the
-- expression index whose first key puts the NULLs after the values.
CREATE INDEX document_records_date ON document_records(doc_type, main_date, id);
CREATE INDEX document_records_date_asc ON document_records(doc_type, (main_date IS NULL), main_date, id);
CREATE INDEX document_records_end ON document_records(doc_type, end_date, id);
CREATE INDEX document_records_end_asc ON document_records(doc_type, (end_date IS NULL), end_date, id);
CREATE INDEX document_records_value ON document_records(doc_type, value_minor, id);
CREATE INDEX document_records_value_asc ON document_records(doc_type, (value_minor IS NULL), value_minor, id);
CREATE INDEX document_records_hash ON document_records(content_hash);
CREATE INDEX document_parties_tax ON document_parties(tax_key, record_id);
