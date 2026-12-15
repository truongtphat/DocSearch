-- AI agent apps allowed to use DocSearch through MCP (M12-T01, D-086).
-- One row per app name (case-insensitive). state: pending until the user approves it, then
-- approved or revoked. text_allowed = 1 only after a second warning. The on/off switch and the
-- accepted warning version are in config [agents], not in this table.
-- Forward-only: never edit this file once released; add 0011_<name>.sql for changes.
-- Timestamps are ISO-8601 UTC.

CREATE TABLE agent_clients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    version_seen TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('pending', 'approved', 'revoked')),
    text_allowed INTEGER NOT NULL DEFAULT 0 CHECK (text_allowed IN (0, 1)),
    first_seen TEXT NOT NULL,
    approved_at TEXT,
    last_used TEXT
);
