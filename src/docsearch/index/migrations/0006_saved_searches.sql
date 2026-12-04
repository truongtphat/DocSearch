-- Saved and recent searches (M5-T06): the query definition only, never the results.
-- Forward-only: never edit this file once released; add 0007_<name>.sql for changes.
-- kind 'saved' = a search the user named; kind 'recent' = a search that ran (name = its query).
-- filters_json is a FilterSpec as canonical JSON (index/codec.py). Timestamps are ISO-8601 UTC.

CREATE TABLE saved_searches (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('saved', 'recent')),
    query TEXT NOT NULL,
    mode TEXT NOT NULL,
    filters_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_used_at TEXT NOT NULL
);

CREATE INDEX idx_saved_kind_used ON saved_searches(kind, last_used_at DESC);
