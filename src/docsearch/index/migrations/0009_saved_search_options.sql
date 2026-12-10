-- Options of saved and recent searches (M11-T04, D-080): match type, sort order and quick period.
-- Old rows get the defaults: All words, relevance, no quick period (NULL).
-- Forward-only: never edit this file once released; add 0010_<name>.sql for changes.

ALTER TABLE saved_searches ADD COLUMN match_type TEXT NOT NULL DEFAULT 'all';
ALTER TABLE saved_searches ADD COLUMN sort_order TEXT NOT NULL DEFAULT 'relevance';
ALTER TABLE saved_searches ADD COLUMN period TEXT;
