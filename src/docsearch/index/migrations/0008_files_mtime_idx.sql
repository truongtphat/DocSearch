-- Index on the modified time of files (M11-T03, D-080): browse by date lists files newest first
-- straight from this index, without reading every file row.
-- Forward-only: never edit this file once released; add 0009_<name>.sql for changes.

CREATE INDEX files_mtime_idx ON files(mtime_ns, id);
