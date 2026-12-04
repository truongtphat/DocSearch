-- OCR job queue, one row per (file, page) that needs OCR (architecture section 4).
-- Forward-only: never edit this file once released; add 0003_<name>.sql for changes.
-- state: pending | running | done | failed (no CHECK, per D-022).
-- lease_until, when set, is ISO-8601 UTC text; a running job whose lease has passed is recovered.
-- attempts is the fencing token: a worker may only complete/fail a job while attempts still matches.

CREATE TABLE ocr_jobs (
    file_id     INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    page        INTEGER NOT NULL,
    state       TEXT    NOT NULL DEFAULT 'pending',
    attempts    INTEGER NOT NULL DEFAULT 0,
    priority    INTEGER NOT NULL DEFAULT 0,
    lease_until TEXT,
    worker      TEXT,
    error       TEXT,
    PRIMARY KEY (file_id, page)
);

-- Claim order: lowest priority value first, then file, then page.
CREATE INDEX ocr_jobs_state_idx ON ocr_jobs(state, priority, file_id, page);
