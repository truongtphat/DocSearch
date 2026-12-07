-- Archive extractions (M9-T08, D-073): what was extracted from which archive, nothing else.
-- Forward-only: never edit this file once released; add 0008_<name>.sql for changes.
-- One row per archive path. state 'done' = extracted into target_path (hash = BLAKE2 of the
-- archive at that time); state 'failed' = not extracted, reason = FailureReason code.
-- Archive problems live only here, never in the failures table. Timestamps are ISO-8601 UTC.

CREATE TABLE archive_extractions (
    id INTEGER PRIMARY KEY,
    archive_path TEXT NOT NULL UNIQUE,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    hash TEXT,                       -- BLAKE2 of the archive when extracted; NULL for failures
    target_path TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('done', 'failed')),
    reason TEXT,                     -- FailureReason code when failed
    files INTEGER NOT NULL DEFAULT 0,
    bytes INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL         -- ISO-8601 UTC
);
