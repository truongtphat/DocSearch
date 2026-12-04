-- Run control flags shared by the GUI/CLI and the OCR worker pool (architecture section 5).
-- Forward-only: never edit this file once released; add 0004_<name>.sql for changes.
-- key   : control flag name, e.g. 'ocr'.
-- value : 'run' | 'paused' | 'stopped' for 'ocr' (no CHECK, per D-022).

CREATE TABLE control (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
