-- Recent tool calls of AI agent apps (M14-T17). One row per tools/call: time, client label, the
-- registered tool name (or unknown) and whether the call was allowed. Nothing else is stored:
-- no arguments, queries, results, counts or error texts. The table keeps the newest 200 rows.
-- Forward-only: never edit this file once released; add 0013_<name>.sql for changes.
-- Timestamps are ISO-8601 UTC.

CREATE TABLE agent_activity (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    client TEXT NOT NULL,
    tool TEXT NOT NULL,
    allowed INTEGER NOT NULL CHECK (allowed IN (0,1))
);
