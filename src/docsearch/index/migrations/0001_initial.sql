-- Initial index schema (architecture section 4).
-- Forward-only: never edit this file once released; add 0002_<name>.sql for changes.
-- Pragmas (WAL, foreign_keys, busy_timeout) are set by index/db.py, not here.
-- The migrator sets PRAGMA user_version = 1 in the same transaction.

CREATE TABLE roots (
    id          INTEGER PRIMARY KEY,
    path        TEXT    NOT NULL UNIQUE,
    online      INTEGER NOT NULL DEFAULT 1 CHECK (online IN (0, 1)),
    last_seen   TEXT
);

CREATE TABLE files (
    id          INTEGER PRIMARY KEY,
    root_id     INTEGER NOT NULL REFERENCES roots(id) ON DELETE CASCADE,
    path        TEXT    NOT NULL UNIQUE,
    size        INTEGER NOT NULL,
    mtime_ns    INTEGER NOT NULL,
    hash        TEXT,
    kind        TEXT    NOT NULL,
    state       TEXT    NOT NULL,
    page_count  INTEGER,
    indexed_at  TEXT
);
CREATE INDEX files_root_idx ON files(root_id);
CREATE INDEX files_hash_idx ON files(hash);
CREATE INDEX files_state_idx ON files(state);

CREATE TABLE pages (
    id              INTEGER PRIMARY KEY,
    file_id         INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    number          INTEGER NOT NULL,
    text_original   TEXT    NOT NULL,
    text_search     TEXT    NOT NULL,
    extra_tokens    TEXT    NOT NULL DEFAULT '',
    source          TEXT    NOT NULL,
    ocr_conf        REAL,
    UNIQUE (file_id, number)
);

-- Accent-insensitive search over the offset-preserving normalized text (D-004).
CREATE VIRTUAL TABLE pages_fts USING fts5(
    text_search,
    extra_tokens,
    content='pages',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

-- Exact search over lower-cased NFC text; diacritics are kept (remove_diacritics 0).
CREATE VIRTUAL TABLE pages_exact USING fts5(
    text_original,
    content='pages',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 0'
);

-- External-content FTS5 tables must be kept in sync by triggers.
CREATE TRIGGER pages_ai AFTER INSERT ON pages BEGIN
    INSERT INTO pages_fts(rowid, text_search, extra_tokens)
        VALUES (new.id, new.text_search, new.extra_tokens);
    INSERT INTO pages_exact(rowid, text_original)
        VALUES (new.id, new.text_original);
END;

CREATE TRIGGER pages_ad AFTER DELETE ON pages BEGIN
    INSERT INTO pages_fts(pages_fts, rowid, text_search, extra_tokens)
        VALUES ('delete', old.id, old.text_search, old.extra_tokens);
    INSERT INTO pages_exact(pages_exact, rowid, text_original)
        VALUES ('delete', old.id, old.text_original);
END;

CREATE TRIGGER pages_au AFTER UPDATE ON pages BEGIN
    INSERT INTO pages_fts(pages_fts, rowid, text_search, extra_tokens)
        VALUES ('delete', old.id, old.text_search, old.extra_tokens);
    INSERT INTO pages_fts(rowid, text_search, extra_tokens)
        VALUES (new.id, new.text_search, new.extra_tokens);
    INSERT INTO pages_exact(pages_exact, rowid, text_original)
        VALUES ('delete', old.id, old.text_original);
    INSERT INTO pages_exact(rowid, text_original)
        VALUES (new.id, new.text_original);
END;

-- Text kept from removed files so a moved file can reuse it (purged after 30 days).
CREATE TABLE removed_files (
    id          INTEGER PRIMARY KEY,
    hash        TEXT    NOT NULL,
    pages       BLOB    NOT NULL,
    removed_at  TEXT    NOT NULL
);
CREATE INDEX removed_files_hash_idx ON removed_files(hash);

-- One row per path that failed. reason is a FailureReason code; detail must hold no document text.
CREATE TABLE failures (
    id           INTEGER PRIMARY KEY,
    file_id      INTEGER REFERENCES files(id) ON DELETE CASCADE,
    path         TEXT    NOT NULL UNIQUE,
    reason       TEXT    NOT NULL,
    detail       TEXT,
    first_seen   TEXT    NOT NULL,
    last_seen    TEXT    NOT NULL,
    retry_count  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX failures_file_idx ON failures(file_id);

CREATE TABLE runs (
    id        INTEGER PRIMARY KEY,
    kind      TEXT    NOT NULL,
    started   TEXT    NOT NULL,
    finished  TEXT,
    new       INTEGER NOT NULL DEFAULT 0,
    changed   INTEGER NOT NULL DEFAULT 0,
    deleted   INTEGER NOT NULL DEFAULT 0,
    moved     INTEGER NOT NULL DEFAULT 0,
    failed    INTEGER NOT NULL DEFAULT 0
);
