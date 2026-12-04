-- Completion time of OCR jobs (M3-T11): the status report derives the OCR rate and ETA from it.
-- Forward-only: never edit this file once released; add 0006_<name>.sql for changes.
-- done_at is ISO-8601 UTC text, written by OcrJobRepository.complete (queue clock). NULL for
-- jobs that were done before this migration and for jobs that are not done.

ALTER TABLE ocr_jobs ADD COLUMN done_at TEXT;
