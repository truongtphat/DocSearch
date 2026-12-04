-- Trigram index for fuzzy search (M3-T10, architecture section 4). Needs SQLite >= 3.34.
-- Forward-only: never edit this file once released; add 0005_<name>.sql for changes.
-- External-content table over pages.text_search (already accent-folded and lower-cased, D-004),
-- so the trigram tokenizer needs no diacritic options. Kept in sync by triggers, as pages_fts.

CREATE VIRTUAL TABLE pages_tri USING fts5(
    text_search,
    content='pages',
    content_rowid='id',
    tokenize='trigram'
);

CREATE TRIGGER pages_tri_ai AFTER INSERT ON pages BEGIN
    INSERT INTO pages_tri(rowid, text_search)
        VALUES (new.id, new.text_search);
END;

CREATE TRIGGER pages_tri_ad AFTER DELETE ON pages BEGIN
    INSERT INTO pages_tri(pages_tri, rowid, text_search)
        VALUES ('delete', old.id, old.text_search);
END;

CREATE TRIGGER pages_tri_au AFTER UPDATE ON pages BEGIN
    INSERT INTO pages_tri(pages_tri, rowid, text_search)
        VALUES ('delete', old.id, old.text_search);
    INSERT INTO pages_tri(rowid, text_search)
        VALUES (new.id, new.text_search);
END;

-- Index the pages that already exist when this migration runs.
INSERT INTO pages_tri(pages_tri) VALUES ('rebuild');
